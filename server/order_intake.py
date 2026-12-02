"""Manual and file-based work-order intake, with preview and atomic persistence."""
import csv
import hashlib
import io
import json
import math
import re
import uuid
import zipfile
from datetime import datetime,timedelta
from flask import g
import authorization as auth
from simulation import runtime as rt
from admin_domain import apply_order_policy

TYPES=['部署','扩容','迁移','下线','负载治理','故障检修']
FIELDS=[('externalId','外部工单编号'),('businessType','业务类型'),('clusterId','集群编号'),
        ('serviceId','服务编号'),('serviceName','服务名称'),('placement','部署类型'),
        ('estimatedLoad','预估资源负载(vCPU)'),('level','工单等级'),('address','运维地址'),
        ('notes','工单说明'),('alarmId','关联告警编号'),('deadline','处理期限')]
MAX_ROWS=500

def ensure(c):
    c.execute('CREATE TABLE IF NOT EXISTS order_intake_requests(id TEXT PRIMARY KEY,owner_id TEXT,payload_hash TEXT,order_ids TEXT,created_at TEXT)')
    c.execute('CREATE TABLE IF NOT EXISTS order_intake_refs(reference TEXT PRIMARY KEY,order_id TEXT NOT NULL REFERENCES work_orders(id))')
    c.execute('CREATE TABLE IF NOT EXISTS order_import_previews(id TEXT PRIMARY KEY,owner_id TEXT,filename TEXT,created_at TEXT,expires_at TEXT,records TEXT,errors TEXT)')
    c.commit()

def catalog():
    user=auth.require('workorder:create')
    with rt.connection() as c:
        allowed=auth.access(c,user,'workorder:create')
        clusters=[{k:s[k] for k in ['id','name','region']} for s in rt.payloads(c,'clusters') if s['id'] in allowed['clusters']]
        services=[{k:u.get(k) for k in ['id','serviceId','serviceName','clusterId','placementMode','originalNode','verifiedNode','address']} for u in rt.active_users(c) if u['id'] in allowed['services']]
        return {'clusters':clusters,'services':services,'types':TYPES,'revision':rt.revision(c),'maxRows':MAX_ROWS}

def clean(value):
    if value is None:return ''
    if isinstance(value,datetime):return value.isoformat(' ',timespec='minutes')
    if isinstance(value,float) and value.is_integer():return str(int(value))
    return str(value).strip()

def prepare(c,raw,imported=False):
    if not isinstance(raw,dict):raise rt.BusinessError('工单记录格式无效')
    r={k:clean(raw.get(k)) for k,_ in FIELDS}
    if imported and not r['externalId']:raise rt.BusinessError('上传工单须填写外部工单编号，用于防止重复导入')
    if len(r['externalId'])>100:raise rt.BusinessError('外部工单编号最多100字')
    if r['externalId'] and c.execute('SELECT 1 FROM order_intake_refs WHERE reference=?',(r['externalId'].casefold(),)).fetchone():raise rt.BusinessError('外部工单编号已录入，请勿重复导入')
    if r['businessType'] not in TYPES:raise rt.BusinessError('请选择有效的业务类型')
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,64}',r['serviceId']):raise rt.BusinessError('服务编号须为1至64位字母、数字、下划线或短横线')
    clusters=rt.payloads(c,'clusters');cluster=next((s for s in clusters if r['clusterId'] in [s['id'],s['name']]),None)
    if not cluster:raise rt.BusinessError('集群编号不存在')
    auth.assert_entity(c,g.principal,'workorder:create','clusters',cluster['id']);r['clusterId']=cluster['id']
    existing=next((u for u in rt.payloads(c,'services') if u['serviceId']==r['serviceId']),None)
    if existing and existing.get('archived'):raise rt.BusinessError('服务已归档，不能创建新的业务工单')
    if r['businessType']=='部署':
        if existing:raise rt.BusinessError('部署服务编号已存在，请改用存量业务类型')
        if not r['serviceName'] or len(r['serviceName'])>100:raise rt.BusinessError('请填写部署服务名称（最多100字）')
        if r['placement'] not in ['单节点','多节点分片','多节点副本']:raise rt.BusinessError('部署工单须选择有效部署类型')
    else:
        if not existing:raise rt.BusinessError('存量业务服务不存在，请先选择基础库中的服务')
        auth.assert_entity(c,g.principal,'workorder:create','services',existing['id'])
        if r['businessType']!='迁移' and existing['clusterId']!=cluster['id']:raise rt.BusinessError('服务与所属集群不一致')
        if r['businessType']=='迁移':
            auth.assert_entity(c,g.principal,'workorder:create','clusters',existing['clusterId'])
            if existing['clusterId']==cluster['id']:raise rt.BusinessError('迁移目标集群须与原集群不同')
        if r['placement'] and r['placement']!=existing['placementMode']:raise rt.BusinessError('部署类型与服务档案不一致')
        if r['serviceName'] and r['serviceName']!=existing['serviceName']:raise rt.BusinessError('服务名称与档案不一致')
        r['placement']=existing['placementMode'];r['serviceName']=existing['serviceName']
    if r['estimatedLoad']:
        try:load=float(r['estimatedLoad'])
        except ValueError:raise rt.BusinessError('预估资源负载须为有效数字') from None
        if not math.isfinite(load) or not 0<load<=100000:raise rt.BusinessError('预估资源负载须大于0且不超过100000 vCPU')
        r['estimatedLoad']=load
    else:
        if r['businessType'] in ['部署','扩容']:raise rt.BusinessError('部署、扩容工单须填写预估资源负载')
        r['estimatedLoad']=None
    r['level']=r['level'] or '中'
    if r['level'] not in ['高','中','低']:raise rt.BusinessError('工单等级须为高、中或低')
    if len(r['address'])>300 or len(r['notes'])>2000:raise rt.BusinessError('地址最多300字，说明最多2000字')
    if r['deadline']:
        try:deadline=datetime.fromisoformat(r['deadline'].replace('T',' '))
        except ValueError:raise rt.BusinessError('处理期限格式无效') from None
        now=datetime.fromisoformat(rt.now())
        if deadline.tzinfo is not None or not now<deadline<=now+timedelta(days=30):raise rt.BusinessError('处理期限须晚于现在，且不超过30天')
        r['deadline']=deadline.isoformat(' ',timespec='seconds')
    if r['alarmId']:
        auth.require('risk:view');auth.assert_entity(c,g.principal,'risk:view','clusters',cluster['id'])
        alarm=c.execute('SELECT cluster_id FROM alarms WHERE id=?',(r['alarmId'],)).fetchone()
        if not alarm or alarm[0]!=cluster['id']:raise rt.BusinessError('关联告警不存在或不属于该集群')
    return r,cluster,existing

def validate_rows(c,rows,imported):
    preview=[];externals=set();new_users=set()
    for index,raw in enumerate(rows):
        errors=[]
        try:
            r,_,existing=prepare(c,raw,imported)
            if r['externalId'] and r['externalId'].casefold() in externals:raise rt.BusinessError('文件中外部工单编号重复')
            if not existing and r['serviceId'] in new_users:raise rt.BusinessError('文件中部署服务编号重复')
            if r['externalId']:externals.add(r['externalId'].casefold())
            if not existing:new_users.add(r['serviceId'])
        except rt.BusinessError as error:errors.append(str(error));r={k:clean(raw.get(k)) if isinstance(raw,dict) else '' for k,_ in FIELDS}
        preview.append({'pool':index+2,'record':r,'errors':errors})
    return preview

def parse_file(filename,data):
    suffix=filename.lower().rsplit('.',1)[-1]
    if len(data)>4*1024*1024:raise rt.BusinessError('文件不能超过4MB')
    if suffix=='csv':
        decoded=None
        for encoding in ['utf-8-sig','gb18030']:
            try:decoded=data.decode(encoding);break
            except UnicodeDecodeError:pass
        if decoded is None:raise rt.BusinessError('CSV编码无法识别，请另存为UTF-8')
        try:table=list(csv.reader(io.StringIO(decoded),strict=True))
        except csv.Error:raise rt.BusinessError('CSV内容格式无效，请使用标准模板') from None
    elif suffix=='xlsx':
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                if sum(f.file_size for f in archive.infolist())>40*1024*1024:raise rt.BusinessError('工作簿解压体积过大')
            from openpyxl import load_workbook
            book=load_workbook(io.BytesIO(data),read_only=True,data_only=False,keep_links=False)
            try:
                if len(book.worksheets)!=1:raise rt.BusinessError('请使用仅包含一个工作表的工单模板')
                table=[]
                for cells in book.worksheets[0].iter_rows():
                    if len(table)>MAX_ROWS:raise rt.BusinessError(f'单次最多导入{MAX_ROWS}条工单')
                    if any(cell.data_type=='f' for cell in cells):raise rt.BusinessError('工单文件不能包含公式，请粘贴为数值后上传')
                    table.append([cell.value for cell in cells])
            finally:book.close()
        except rt.BusinessError:raise
        except Exception:raise rt.BusinessError('无法读取Excel文件，请使用有效的xlsx模板') from None
    else:raise rt.BusinessError('仅支持CSV或xlsx工单清单，PDF/图片不能作为批量工单表导入')
    table=[row for row in table if any(clean(v) for v in row)]
    if len(table)<2:raise rt.BusinessError('文件没有工单数据，请填写模板后上传')
    if len(table)>MAX_ROWS+1:raise rt.BusinessError(f'单次最多导入{MAX_ROWS}条工单')
    names={label:key for key,label in FIELDS};names.update({key:key for key,_ in FIELDS})
    headers=[clean(v) for v in table[0]]
    if any(h not in names for h in headers):raise rt.BusinessError('存在不支持的列，请使用下载的工单模板')
    mapped=[names[h] for h in headers]
    if len(set(mapped))!=len(mapped):raise rt.BusinessError('文件表头重复')
    if not {'externalId','businessType','clusterId','serviceId'}<=set(mapped):raise rt.BusinessError('缺少外部工单编号、业务类型、集群编号或服务编号列')
    return [{k:clean(row[i]) if i<len(row) else '' for i,k in enumerate(mapped)} for row in table[1:]]

def preview(filename,data):
    auth.require('workorder:create');rows=parse_file(filename,data)
    with rt.connection() as c:
        ensure(c);checked=validate_rows(c,rows,True);token=uuid.uuid4().hex
        errors=sum(bool(r['errors']) for r in checked);now=rt.now()
        c.execute('INSERT INTO order_import_previews VALUES(?,?,?,?,?,?,?)',(token,g.principal['id'],filename[:200],now,(datetime.fromisoformat(now)+timedelta(minutes=30)).isoformat(' '),rt.j(rows),rt.j(checked)))
        c.commit()
    return {'token':token,'rows':checked,'total':len(checked),'valid':len(checked)-errors,'invalid':errors,'expiresInMinutes':30}

def persist_one(c,r,cluster,user,source):
    actor=g.principal;now=rt.now()
    if user is None:
        user={'id':str(uuid.uuid4()),'serviceId':r['serviceId'],'serviceName':r['serviceName'],'clusterId':cluster['id'],
              'clusterName':cluster['name'],'region':cluster['region'],'zone':cluster['region'],'domain':cluster['domain'],'campus':cluster['campus'],
              'centerId':cluster['centerId'],'poolId':cluster['poolId'],'placementMode':r['placement'],'originalNode':'UNKNOWN','verifiedNode':'UNKNOWN',
              'source':'工单录入','checkStatus':'待校核','notes':'部署工单创建的待校核档案','assetId':'NEW-'+uuid.uuid4().hex,
              'createdAt':now,'updatedAt':now,'archived':False,'history':[],'serviceType':'未分类','usageCategory':'未分类','controlled':False,'adjustable':False}
        entry={'time':now,'type':'新增','actor':actor['name'],'remark':'部署工单录入','changes':[{'field':'服务编号','key':'serviceId','before':'—','after':user['serviceId']}]};user['history']=[entry]
        c.execute('INSERT INTO services VALUES(?,?,?,?,?,?,?)',(user['id'],cluster['id'],user['assetId'],user['placementMode'],'UNKNOWN','UNKNOWN',rt.j(user)))
        rt.put_profile(c,rt.empty_profile(user));c.execute('INSERT INTO node_history VALUES(?,?,?,?)',(uuid.uuid4().hex,user['id'],now,rt.j(entry)))
    ident='GD-'+datetime.fromisoformat(now).strftime('%Y%m%d')+'-'+uuid.uuid4().hex[:10].upper()
    known=user['verifiedNode'] if user['verifiedNode'] in rt.NODES else user['originalNode']
    entry={'time':now,'actor':actor['name'],'content':'手工录入工单' if source=='manual' else '上传工单入库','result':'待派单'}
    order={'id':ident,'externalId':r['externalId'],'source':source,'createdBy':actor['id'],'serviceKey':user['id'],'serviceId':user['serviceId'],'serviceName':user['serviceName'],
           'clusterId':cluster['id'],'cluster':cluster['name'],'sourceClusterId':user['clusterId'] if r['businessType']=='迁移' else None,
           'businessType':r['businessType'],'type':'业务受理' if r['businessType'] in TYPES[:4] else r['businessType'],
           'address':r['address'] or user.get('address') or '待补充','notes':r['notes'],'placement':r['placement'],'originalNode':known if known in rt.NODES else None,
           'estimatedLoad':r['estimatedLoad'],'actualNode':None,'recommendation':None,'level':r['level'],'status':'待派单','worker':'','workerId':None,
           'alarmId':r['alarmId'] or None,'createdAt':now,'deadline':(datetime.fromisoformat(now)+timedelta(hours=24)).isoformat(' '),'records':[entry],'attachments':[]}
    apply_order_policy(c,order,cluster['region'])
    if r['deadline']:order['deadline']=r['deadline']
    c.execute('INSERT INTO work_orders VALUES(?,?,?,?,?,?,?,?)',(ident,user['id'],cluster['id'],None,order['alarmId'],order['businessType'],'待派单',rt.j(order)))
    c.execute('INSERT INTO work_order_history VALUES(?,?,?,?)',(uuid.uuid4().hex,ident,now,rt.j(entry)))
    if r['externalId']:c.execute('INSERT INTO order_intake_refs VALUES(?,?)',(r['externalId'].casefold(),ident))
    auth.event(c,'业务操作',entry['content'],after={'id':ident,'externalId':r['externalId'],'businessType':r['businessType'],'clusterId':cluster['id']},cluster_ids=[cluster['id']])
    return ident

def commit(body):
    actor=auth.require('workorder:create')
    request_id=body.get('requestId') or body.get('token')
    if not isinstance(request_id,str) or not re.fullmatch(r'[A-Za-z0-9_-]{8,100}',request_id):raise rt.BusinessError('请求缺少有效的防重复编号，请重新打开录入窗口')
    with rt.LOCK,rt.connection() as c:
        ensure(c);c.execute('BEGIN IMMEDIATE')
        try:
            source='manual';rows=[body.get('record')]
            if body.get('token'):
                p=c.execute('SELECT * FROM order_import_previews WHERE id=? AND owner_id=?',(body['token'],actor['id'])).fetchone()
                if not p:raise rt.BusinessError('上传预览不存在或无权访问',404)
                if p['expires_at']<rt.now():raise rt.BusinessError('上传预览已过期，请重新上传',409)
                rows=json.loads(p['records']);source='file-import'
            digest=hashlib.sha256(rt.j({'rows':rows,'source':source}).encode()).hexdigest()
            previous=c.execute('SELECT * FROM order_intake_requests WHERE id=?',(request_id,)).fetchone()
            if previous:
                if previous['owner_id']!=actor['id']:raise rt.BusinessError('请求编号已被占用',403)
                if previous['payload_hash']!=digest:raise rt.BusinessError('已提交请求的内容发生变化，请重新打开录入窗口',409)
                ids=json.loads(previous['order_ids'])
                for ident in ids:auth.assert_entity(c,actor,'workorder:create','orders',ident)
                c.commit();return ids,True
            rt.expect_revision(c,body)
            checked=validate_rows(c,rows,source!='manual')
            invalid=[r for r in checked if r['errors']]
            if invalid:raise rt.BusinessError('；'.join(f"第{r['pool']}行：{'、'.join(r['errors'])}" for r in invalid[:8]))
            ids=[]
            for row in rows:
                r,cluster,user=prepare(c,row,source!='manual');ids.append(persist_one(c,r,cluster,user,source))
            c.execute('INSERT INTO order_intake_requests VALUES(?,?,?,?,?)',(request_id,actor['id'],digest,rt.j(ids),rt.now()))
            c.execute("UPDATE metadata SET value=? WHERE key='runtime_revision'",(str(rt.revision(c)+1),));c.commit()
            return ids,False
        except Exception:c.rollback();raise
