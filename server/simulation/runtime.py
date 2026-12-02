"""Mutable business runtime, isolated from the reproducible simulation seed."""
import copy
import json
import os
import shutil
import sqlite3
import tempfile
import threading
import uuid
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
LOCK=threading.RLock()
NODES=['A','B','C']
LOAD_TYPES=['关键服务','弹性任务','常规服务']
ORDER_STATES=['待派单','已分配','处理中','待反馈','待审核','已退回','已超时','已完成','已闭环']

def now(): return datetime.now(timezone(timedelta(hours=8))).strftime('%Y-%m-%d %H:%M:%S')
def j(v): return json.dumps(v,ensure_ascii=False,separators=(',',':'),allow_nan=False)
def seed_folder(): return Path(os.environ.get('CLOUDSCOPE_SIMULATION_DIR',ROOT/'data/public_demo_v3')).resolve()
def db_path():
    if os.environ.get('CLOUDSCOPE_RUNTIME_DB_PATH'): return Path(os.environ['CLOUDSCOPE_RUNTIME_DB_PATH']).resolve()
    if os.environ.get('CLOUDSCOPE_SIMULATION_DIR'): return seed_folder().with_suffix('.runtime.sqlite3')
    return ROOT/'server/runtime_cloudscope_v3.sqlite3'

class BusinessError(ValueError):
    def __init__(self,message,status=400): super().__init__(message); self.status=status

@lru_cache(maxsize=12)
def _seed(path,mtime): return json.loads(Path(path).read_text(encoding='utf-8'))
def seed(view):
    p=seed_folder()/'pages'/f'{view}.json'
    if not p.is_file(): raise BusinessError('新版仿真数据尚未生成，请先运行 server/simulation/generate.py',503)
    return copy.deepcopy(_seed(str(p),p.stat().st_mtime_ns))

def ensure_database():
    path=db_path()
    with LOCK:
        if path.exists(): return path
        source=seed_folder()/'simulation.sqlite3'
        if not source.is_file(): raise BusinessError('没有找到新版仿真数据库',503)
        path.parent.mkdir(parents=True,exist_ok=True)
        fd,tmp=tempfile.mkstemp(prefix='.runtime-',dir=path.parent); os.close(fd)
        try:
            shutil.copyfile(source,tmp)
            with sqlite3.connect(tmp) as c:
                c.execute("INSERT OR REPLACE INTO metadata VALUES ('runtime_revision','0')")
                c.execute('CREATE TABLE IF NOT EXISTS runtime_audit(id TEXT PRIMARY KEY,time TEXT,actor TEXT,operation TEXT,entity_id TEXT,payload TEXT)')
                c.execute('CREATE TABLE IF NOT EXISTS runtime_overrides(kind TEXT,id TEXT,payload TEXT,PRIMARY KEY(kind,id))')
                c.execute('CREATE TABLE IF NOT EXISTS forecast_runs(id TEXT PRIMARY KEY,revision INTEGER,payload TEXT)')
            c.close()
            try:os.link(tmp,path)
            except FileExistsError:pass
        finally:
            if os.path.exists(tmp): os.remove(tmp)
    return path

@contextmanager
def connection():
    c=sqlite3.connect(ensure_database(),timeout=30); c.row_factory=sqlite3.Row; c.execute('PRAGMA foreign_keys=ON')
    try: yield c
    finally: c.close()

def revision(c):
    row=c.execute("SELECT value FROM metadata WHERE key='runtime_revision'").fetchone()
    return int(row[0]) if row else 0

def expect_revision(c,body):
    if type(body.get('revision')) is not int: raise BusinessError('请求缺少数据版本，请刷新后重试')
    if body['revision']!=revision(c): raise BusinessError('数据已被其他操作更新，请刷新后重新提交',409)

def audit(c,operation,entity,actor,payload):
    c.execute('INSERT INTO runtime_audit VALUES (?,?,?,?,?,?)',(str(uuid.uuid4()),now(),actor or '平台演示操作员',operation,entity,j(payload)))
    from flask import has_request_context,g
    if has_request_context() and getattr(g,'principal',None):
        from authorization import event
        label={'user.upsert':'维护服务档案','user.archive':'归档服务档案','profile.review':'画像人工校验','alarm.confirm':'确认告警','alarm.draft':'保存处置草稿','alarm.maintain':'提交告警处置','alarm.visit':'提交服务回访','alarm.close':'关闭告警','order.assign':'分配工单','order.start':'开始实施','order.save':'保存反馈草稿','order.feedback':'提交运维反馈','order.approve':'审核完成工单','order.return':'退回工单'}.get(operation,operation)
        before=None;after={'记录编号':entity,**payload}
        if operation=='user.upsert':before={v['field']:v['before'] for v in payload.get('changes',[])};after={'记录编号':entity,**{v['field']:v['after'] for v in payload.get('changes',[])}}
        elif operation=='profile.review':before={'资源负载类别':payload.get('before')};after={'记录编号':entity,'资源负载类别':payload.get('after'),'说明':payload.get('notes')}
        elif operation.startswith('alarm.'):before={'状态':payload.get('before')};after={'记录编号':entity,'状态':payload.get('after'),'表单':payload.get('data')}
        elif operation.startswith('order.'):before={'状态':payload.get('beforeStatus')};after={'记录编号':entity,'状态':payload.get('afterStatus'),'处理结果':payload.get('result')}
        event(c,'业务操作',label,before,after,cluster_ids=__import__('authorization').access(c,g.principal,'business:view')['clusters'])

def payloads(c,table): return [json.loads(row[0]) for row in c.execute(f'SELECT payload FROM {table} ORDER BY rowid')]
def active_users(c): return [u for u in payloads(c,'services') if not u.get('archived')]
def user_by_id(c,ident):
    row=c.execute('SELECT payload FROM services WHERE id=?',(ident,)).fetchone()
    if not row: raise BusinessError('服务不存在',404)
    return json.loads(row[0])
def put_user(c,u):
    c.execute('UPDATE services SET cluster_id=?,placement_mode=?,original_node=?,verified_node=?,payload=? WHERE id=?',
              (u['clusterId'],u['placementMode'],u['originalNode'],u['verifiedNode'],j(u),u['id']))
def put_profile(c,p):
    c.execute('INSERT OR REPLACE INTO service_profiles VALUES (?,?,?,?,?)',(p['id'],p['originalType'],p['currentType'],p['checkStatus'],j(p)))

def normalize_profile(u,p):
    out={**u,**p}; out['series']=p.get('series24',p.get('series',[])); out.setdefault('months',[]); out.setdefault('seasons',{})
    out.setdefault('history',[]); out.setdefault('features',None); out.setdefault('attributes',{'continuityRequired':u.get('continuityRequired',False),'shiftable':u.get('adjustable',False)})
    return out


@lru_cache(maxsize=3)
def daily_features(path,mtime):
    import math
    conn=sqlite3.connect('file:'+Path(path).as_posix()+'?mode=ro',uri=True)
    try:
        rows=conn.execute('SELECT service_id,substr(time,1,10),AVG(requested_cpu),AVG(requested_cpu*requested_cpu) FROM service_samples GROUP BY service_id,substr(time,1,10)')
        out={}
        for ident,day,avg,square in rows:out.setdefault(ident,{})[day]=round(math.sqrt(max(0,square-avg*avg))/avg*100,3) if avg>0 else 0
        return out
    finally:conn.close()

def snapshots(c):
    base=seed('baselib'); meta=base['meta']; services=sorted(active_users(c),key=lambda u:u.get('updatedAt',''),reverse=True); byuser={u['id']:u for u in services}
    clusters=payloads(c,'clusters'); pools=payloads(c,'pools'); centers=payloads(c,'centers')
    profiles0={p['id']:p for p in payloads(c,'service_profiles')}
    seedprofiles={p['id']:p for p in seed('profile')['data']['records']}
    profiles=[normalize_profile(u,{**seedprofiles.get(u['id'],{}),**profiles0.get(u['id'],{})}) for u in services]
    seed_db=seed_folder()/'simulation.sqlite3';daily=daily_features(str(seed_db),seed_db.stat().st_mtime_ns)
    for p in profiles:p['dailyCv']=daily.get(p['id'],{})
    # Profile status and node-check status intentionally remain separate page fields.
    alarms=payloads(c,'alarms'); alarm_by_id={a['id']:a for a in alarms}
    latency_b_ms=seed('balance')['data']; records=[]
    overlays={(r['kind'],r['id']):json.loads(r['payload']) for r in c.execute('SELECT * FROM runtime_overrides')}
    for original in latency_b_ms['records']:
        row={**original,**alarm_by_id.get(original.get('alarmId'),{}),**overlays.get(('alarm',original['id']),{})}
        row['id']=original['id']; row.setdefault('alarmId',original.get('alarmId')); row.setdefault('owner','未分配')
        row.setdefault('maintenance',None);row.setdefault('followup',None);row.setdefault('closure',None);row.setdefault('eligible',False)
        row['history']=[{**h,'id':h.get('id',f'{row["id"]}-H{i}'),'type':h.get('type',h.get('result','告警记录')),'content':h.get('content',h.get('result',''))} for i,h in enumerate(row.get('history',[]))]
        records.append(row)
    allusers={u['id']:u for u in payloads(c,'services')}; allprofiles={p['id']:p for p in profiles}
    orders=payloads(c,'work_orders'); cluster_by_id={s['id']:s for s in clusters}
    for o in orders:
        o['overdue']=o['status']=='已超时' or (o['status'] not in ['已完成','已闭环'] and len(o.get('deadline',''))>=19 and o['deadline']<now())
        u=allusers.get(o.get('serviceKey'),{}); p=allprofiles.get(o.get('serviceKey'),{})
        o['serviceName']=u.get('serviceName',o['serviceName']);o['serviceId']=u.get('serviceId',o['serviceId'])
        a=alarm_by_id.get(o.get('alarmId'));o['alarms']=[{'id':a['id'],'type':a['type'],'cluster':a['clusterName'],'status':a['status'],'metric':f"最大CPU利用率负载偏斜度 {a['maxUtilizationSkew']}%"}] if a else []
        o['userProfile']={'loadType':p.get('currentType','待识别'),'load':(p.get('features') or {}).get('avg'),'controlled':'是' if u.get('controlled') else '否','adjustable':'是' if u.get('adjustable') else '否'}
        for f in o.get('attachments',[]):
            if f.get('path'): f['data']='/api/platform/attachments/'+f['id']
    workers=payloads(c,'workers')
    for w in workers:
        assigned=[o for o in orders if o.get('workerId')==w['id']]; closed=[o for o in assigned if o['status'] in ['已完成','已闭环']]
        w['active']=len(assigned)-len(closed);w['closed']=len(closed)
        w['rate']=round(sum(o['records'][-1]['time']<=o['deadline'] for o in closed)/len(closed)*100,2) if closed else None
    dashboard=seed('dashboard')['data']; dashboard.update({'summary':{'centers':len(centers),'clusters':len(clusters),'services':len(services),'orders':len(orders)},
        'risk':dict(Counter(a['riskLevel'] for a in alarms)),'serviceTypes':dict(Counter(u.get('serviceType','未分类') for u in services)),
        'usageCategories':dict(Counter(u.get('usageCategory','未分类') for u in services)),'loadTypes':dict(Counter(p['currentType'] for p in profiles)),
        'workorderStatuses':[{'name':state,'value':sum(o['status']==state for o in orders)} for state in ORDER_STATES],
        'resources':{'batchRatio':sum(u.get('isBatch',False) for u in services)/len(services)*100 if services else 0,
                     'autoscalingRatio':sum(u.get('autoscalingEnabled',False) for u in services)/len(services)*100 if services else 0,
                     'replicatedRatio':sum(u.get('isReplicated',False) for u in services)/len(services)*100 if services else 0}})
    dashboard['regions']=[{'name':r,'clusters':sum(s['region']==r for s in clusters),'services':sum(u['region']==r for u in services)} for r in ['晨曦分区','星河分区','远帆分区','流光分区']]
    # Actual order event timestamps, not a second static trend series.
    last_event=max([meta['asOf']]+[o['createdAt'][:10] for o in orders]+[o['records'][-1]['time'][:10] for o in orders if o['status'] in ['已完成','已闭环'] and o.get('records')])
    days=[(datetime.fromisoformat(last_event)-timedelta(days=k)).strftime('%Y-%m-%d') for k in reversed(range(7))]
    dashboard['trend7Days']=[{'date':d,'createdOrders':sum(o['createdAt'].startswith(d) for o in orders),'completedOrders':sum(o['status'] in ['已完成','已闭环'] and o['records'][-1]['time'].startswith(d) for o in orders)} for d in days]
    work={'orders':sorted(orders,key=lambda o:(o['createdAt'],o['id']),reverse=True),'workers':workers,'statusDist':dashboard['workorderStatuses'],
          'trend':{'labels':[d[5:] for d in days],'unit':'单','series':[{'name':'新增','data':[v['createdOrders'] for v in dashboard['trend7Days']],'color':'#00bfff'},{'name':'闭环','data':[v['completedOrders'] for v in dashboard['trend7Days']],'color':'#2ee6a8'}]}}
    dynamic=seed('dynamic')['data']; dynamic.update({'clusters':clusters,'pools':pools,'services':services})
    last=meta['asOf']; series={s['id']:[dict(v) for v in c.execute('SELECT * FROM cluster_samples WHERE cluster_id=? AND time>=? ORDER BY time',(s['id'],last))] for s in clusters}
    dynamic['clusterDay']=series
    dynamic['riskServices']=[]
    for u in services:
        sample=series.get(u['clusterId'],[]); maxu=max((v['utilization_skew_pct'] for v in sample),default=None)
        if maxu is None: continue
        grade=next((a['risk'] for a in alarms if a['clusterId']==u['clusterId']),'轻度')
        node=u.get('verifiedNode') if u.get('verifiedNode') in NODES else u.get('originalNode') if u.get('originalNode') in NODES else ''
        dynamic['riskServices'].append({**u,'node':node,'area':'演示域星云资源园区'+u['region'],'areaType':{'在线业务':'online','数据服务':'data','批处理业务':'batch'}.get(cluster_by_id[u['clusterId']].get('category'),'online'),
            'riskLevel':{'轻度':'低风险','中度':'中风险','严重':'高风险'}[grade],'riskMetric':maxu,'balanceDegree':maxu,
            'serviceType':u.get('serviceType','未分类'),'latencySeries':{p:[round(sum(v['latency_'+p.lower()+'_ms'] for v in sample[h*4:h*4+4])/4,4) for h in range(24)] for p in NODES}})
    result={'revision':revision(c),'meta':meta,'pages':{'dashboard':dashboard,'baselib':{'records':services,'clusters':clusters,'pools':pools,'centers':centers},
            'balance':{'records':records,'alarms':alarms},'dynamic':dynamic,'profile':{'records':profiles},'workorder':work}}
    from admin_domain import apply_policies
    from authorization import scoped_snapshot
    from flask import has_request_context
    apply_policies(c,result)
    return scoped_snapshot(c,result) if has_request_context() else result

@contextmanager
def mutation(body):
    with LOCK,connection() as c:
        c.execute('BEGIN IMMEDIATE')
        try:
            expect_revision(c,body);yield c
            c.execute("UPDATE metadata SET value=? WHERE key='runtime_revision'",(str(revision(c)+1),));c.commit()
        except Exception:
            c.rollback();raise

def empty_profile(u):
    return {'id':u['id'],'originalType':'待识别','currentType':'待识别','confidence':None,'features':None,'series24':[],'series96':[],
            'seasons':{},'months':[],'generatedAt':now(),'checkStatus':'待校验','reviewer':'','checkedAt':'','reviewNotes':'','history':[],
            'basis':['该服务暂无历史采样，不能自动识别资源负载类别。']}

def validate_user(c,row,current=None):
    import re
    fields=['serviceId','serviceName','clusterName','placementMode','originalNode','verifiedNode','checkStatus','source']
    for k in fields:
        if not isinstance(row.get(k),str) or not row[k].strip(): raise BusinessError('请填写服务必填字段：'+k)
    if not re.fullmatch(r'[\w-]{1,64}',row['serviceId'],flags=re.ASCII): raise BusinessError('服务编号格式错误')
    if row['placementMode'] not in ['单节点','多节点分片','多节点副本'] or row['checkStatus'] not in ['已校核','待校核','校核异常']: raise BusinessError('部署方式或校核状态无效')
    valid=['A','B','C','UNKNOWN'] if row['placementMode']=='单节点' else ['NA','UNKNOWN']
    if any(row[k] not in ['A','B','C','NA','UNKNOWN'] for k in ['originalNode','verifiedNode']) or (row['checkStatus']!='校核异常' and any(row[k] not in valid for k in ['originalNode','verifiedNode'])): raise BusinessError('节点归属与部署方式冲突')
    if row['checkStatus']=='已校核' and row['verifiedNode'] not in (NODES if row['placementMode']=='单节点' else ['NA']): raise BusinessError('已校核记录必须填写确认节点归属')
    cluster=next((s for s in payloads(c,'clusters') if s['name']==row['clusterName']),None)
    if not cluster: raise BusinessError('集群不存在，请选择基础库中的现有集群')
    if current and current['clusterName']==row['clusterName'] and row.get('region')!=cluster['region']: raise BusinessError('所属区域必须与所选集群一致')
    for other in payloads(c,'services'):
        if other['serviceId']==row['serviceId'] and (not current or other['id']!=current['id']): raise BusinessError('服务编号已存在（含已归档档案）',409)
    if any(len(str(row.get(k,'')))>2000 for k in fields+['notes']): raise BusinessError('字段内容过长')
    return cluster

def save_users(body):
    updates=body.get('upserts',[]); deleted=body.get('deletedIds',[])
    if not isinstance(updates,list) or not isinstance(deleted,list) or len(updates)+len(deleted)>5000: raise BusinessError('批量修改格式或数量无效')
    if any(not isinstance(r,dict) or not isinstance(r.get('id'),str) for r in updates) or any(not isinstance(v,str) for v in deleted):raise BusinessError('服务记录格式无效')
    if len({r.get('id') for r in updates})!=len(updates) or set(deleted)&{r.get('id') for r in updates}:raise BusinessError('同一服务不能重复修改或同时删除')
    with mutation(body) as c:
        for row in updates:
            ident=row.get('id') or str(uuid.uuid4()); stored=c.execute('SELECT payload FROM services WHERE id=?',(ident,)).fetchone(); old=json.loads(stored[0]) if stored else None
            if old and old.get('archived'): raise BusinessError('服务已归档，不能修改',409)
            s=validate_user(c,row,old); actor=(row.get('history') or [{}])[-1].get('actor','平台演示操作员')
            allowed=['serviceId','serviceName','clusterName','placementMode','originalNode','verifiedNode','source','checkStatus','notes','region']
            u={**(old or {}),**{k:row.get(k,'') for k in allowed},'id':ident,'clusterId':s['id'],'region':s['region'],'zone':s['region'],
               'campus':s['campus'],'domain':s['domain'],'centerId':s['centerId'],'poolId':s['poolId'],'updatedAt':now(),'archived':False}
            if not old:
                u.update({'assetId':'NEW-'+str(uuid.uuid4()),'createdAt':now(),'history':[],'serviceType':'未分类','usageCategory':'未分类','controlled':False,'adjustable':False,'autoscalingEnabled':False,'isBatch':False,'isReplicated':False})
                c.execute('INSERT INTO services VALUES (?,?,?,?,?,?,?)',(ident,u['clusterId'],u['assetId'],u['placementMode'],u['originalNode'],u['verifiedNode'],j(u)))
                put_profile(c,empty_profile(u))
            changes=[{'field':{'serviceId':'服务编号','serviceName':'服务名称','region':'所属区域','clusterName':'集群名称','placementMode':'部署类型','originalNode':'原始接入节点归属','verifiedNode':'校核后节点归属','source':'数据来源','checkStatus':'校核状态','notes':'备注'}.get(k,k),'key':k,'before':(old or {}).get(k,'—'),'after':u[k]} for k in allowed if (old or {}).get(k)!=u[k]]
            entry={'time':now(),'type':((row.get('history') or [{}])[-1].get('type') if (row.get('history') or [{}])[-1].get('type') in ['编辑','新增','节点归属校核','批量校核','批量修改','批量导入'] else ('编辑' if old else '新增')),'actor':actor,'remark':str((row.get('history') or [{}])[-1].get('remark',row.get('notes','')))[:2000],'changes':changes}
            u['history']=[*(old or {}).get('history',[]),entry];put_user(c,u)
            c.execute('INSERT INTO node_history VALUES (?,?,?,?)',(str(uuid.uuid4()),ident,entry['time'],j(entry)))
            audit(c,'user.upsert',ident,actor,{'changes':changes})
        for ident in deleted:
            u=user_by_id(c,ident);u['archived']=True;u['updatedAt']=now();put_user(c,u);audit(c,'user.archive',ident,'平台演示操作员',{})


def review_profile(body):
    ident=body.get('id'); typ=body.get('type');actor=str(body.get('actor','')).strip();notes=str(body.get('notes','')).strip()
    if typ not in LOAD_TYPES or not actor or not notes or len(actor)>60 or len(notes)>1000: raise BusinessError('请填写有效资源负载类型、校验人和校验说明')
    with mutation(body) as c:
        u=user_by_id(c,ident)
        if u.get('archived'): raise BusinessError('服务已归档',409)
        row=c.execute('SELECT payload FROM service_profiles WHERE service_id=?',(ident,)).fetchone();p=json.loads(row[0]) if row else empty_profile(u)
        status='已确认' if typ==p['originalType'] else '已修正'
        h={'time':now(),'before':p['currentType'],'after':typ,'original':p['originalType'],'status':status,'actor':actor,'notes':notes}
        p.update({'currentType':typ,'checkStatus':status,'checkedAt':now(),'updatedAt':now(),'reviewer':actor,'reviewNotes':notes,'history':[*p.get('history',[]),h]})
        put_profile(c,p);c.execute('INSERT INTO profile_history VALUES (?,?,?,?)',(str(uuid.uuid4()),ident,now(),j(h)));audit(c,'profile.review',ident,actor,h)

def alarm_action(body):
    ident=body.get('id');action=body.get('action');data=body.get('data') or {};actor=str(body.get('actor','')).strip()
    if not actor or len(actor)>60: raise BusinessError('请填写操作人')
    with mutation(body) as c:
        from flask import has_request_context
        from view_api import balance_view
        records=balance_view(c)['records'] if has_request_context() else snapshots(c)['pages']['balance']['records']
        r=next((r for r in records if r['id']==ident),None)
        if not r: raise BusinessError('告警不存在',404)
        allowed={'confirm':'待确认','draft':'处理中','maintain':'处理中','visit':'待回访','close':'待关闭'}
        if r['status']!=allowed.get(action): raise BusinessError('当前告警状态不允许此操作',409)
        before=r['status'];r['owner']=actor if action=='confirm' else r.get('owner',actor)
        required={'maintain':['method','owner','start','end','description','result','needVisit'],'visit':['target','time','method','feedback','solved','advice'],'close':['reason']} 
        if any(not str(data.get(k,'')).strip() for k in required.get(action,[])): raise BusinessError('请完整填写必要字段')
        def dt(v):
            try:return datetime.fromisoformat(str(v).replace('T',' ').replace('Z',''))
            except (ValueError,TypeError):raise BusinessError('操作时间格式无效')
        if action=='confirm':r.update(status='处理中',confirmedAt=now())
        if action in ['draft','maintain']:
            if action=='maintain':
                if data['result'] not in ['已解决','未解决'] or data['needVisit'] not in ['是','否']:raise BusinessError('处置结果无效')
                if dt(data['start'])<dt(r['first']) or dt(data['end'])<dt(data['start']) or dt(data['end'])>dt(now()):raise BusinessError('处置起止时间无效')
                r['status']='处理中' if data['result']=='未解决' else '待回访' if data['needVisit']=='是' else '待关闭';r['eligible']=r['status']=='待关闭';r['followup']=None
            r['maintenance']={**data,'submitted':action=='maintain'};r['owner']=data.get('owner') or r['owner']
        if action=='visit':
            if data['solved'] not in ['是','否'] or dt(data['time'])<dt(r['maintenance']['end']) or dt(data['time'])>dt(now()):raise BusinessError('回访结果或时间无效')
            r['followup']=data;r['status']='待关闭' if data['solved']=='是' else '处理中';r['eligible']=data['solved']=='是'
        if action=='close':
            if not r.get('eligible') or (r.get('maintenance') or {}).get('result')!='已解决' or data.get('confirmed') is not True:raise BusinessError('尚未满足关闭条件')
            if r['maintenance']['needVisit']=='是' and (r.get('followup') or {}).get('solved')!='是':raise BusinessError('请先完成回访')
            r.update(status='已关闭',closedAt=now(),closure={**data,'actor':actor,'time':now()})
        label={'confirm':'确认告警','draft':'保存处置草稿','maintain':'运维处置','visit':'服务回访','close':'关闭告警'}[action]
        h={'id':str(uuid.uuid4()),'time':now(),'actor':actor,'action':action,'type':label,'content':label,'before':before,'after':r['status'],'data':data,'remark':data.get('description') or data.get('feedback') or data.get('reason','')}
        r['history'].append(h)
        if r['kind']=='cluster':
            alarm=next(a for a in payloads(c,'alarms') if a['id']==r['alarmId']);alarm.update({k:r.get(k) for k in ['status','owner','history','maintenance','followup','closure','eligible','confirmedAt','closedAt']});c.execute('UPDATE alarms SET status=?,payload=? WHERE id=?',(r['status'],j(alarm),alarm['id']))
            if action=='confirm':
                from admin_domain import trigger_order_policy
                alarm['risk']=r['risk'];trigger_order_policy(c,alarm)
        else:c.execute('INSERT OR REPLACE INTO runtime_overrides VALUES (?,?,?)',('alarm',ident,j(r)))
        audit(c,'alarm.'+action,ident,actor,h)


def order_action(body):
    ident=body.get('id');action=body.get('action');p=body.get('payload') or {}
    allowed={'待派单':['assign'],'已分配':['start'],'处理中':['feedback','save'],'已超时':['feedback','save'],'待反馈':['feedback','save'],'已退回':['feedback','save'],'待审核':['approve','return']}
    with mutation(body) as c:
        row=c.execute('SELECT * FROM work_orders WHERE id=?',(ident,)).fetchone()
        if not row:raise BusinessError('工单不存在',404)
        o=json.loads(row['payload'])
        if action not in allowed.get(o['status'],[]):raise BusinessError('当前工单状态不支持此操作',409)
        worker_id=row['worker_id'];actor=p.get('worker') or '平台演示操作员'
        if action=='assign':
            w=next((w for w in payloads(c,'workers') if w['name']==p.get('worker')),None)
            if not w:raise BusinessError('请选择有效负责人')
            worker_id=w['id'];o.update(worker=w['name'],workerId=w['id'],status='已分配')
        if action=='start':o['status']='处理中'
        if action in ['save','feedback']:
            f=p.get('feedback') or {};load=f.get('load')
            if load not in ['',None]:
                try:load=float(load)
                except (ValueError,TypeError):raise BusinessError('实际资源负载格式错误')
                if not 0<load<=100000:raise BusinessError('实际资源负载须大于0且不超过100000')
            if action=='feedback':
                for k in ['node','artifactState','loadType','load','controlled','adjustable','worker','time','result']:
                    if not str(f.get(k,'')).strip():raise BusinessError('运维反馈必填字段缺失：'+k)
                valid=['A','B','C'] if o.get('placement')=='单节点' else ['ABC']
                if f['node'] not in valid or f['loadType'] not in LOAD_TYPES or f['controlled'] not in ['是','否'] or f['adjustable'] not in ['是','否'] or f['result'] not in ['正常','实施完成','异常']:raise BusinessError('节点归属、实施结果或服务属性无效')
                try:t=datetime.fromisoformat(f['time'].replace('T',' '))
                except (ValueError,TypeError):raise BusinessError('反馈时间无效')
                if t>datetime.fromisoformat(now()) or t<datetime.fromisoformat(o['createdAt']).replace(second=0,microsecond=0):raise BusinessError('反馈时间不能晚于现在或早于工单创建时间')
                if f['result']=='异常' and not str(f.get('reason','')).strip():raise BusinessError('请填写异常原因')
                o.update(status='待审核',actualNode=f['node'])
            files=f.get('attachments',[])
            if not isinstance(files,list) or len(files)>9 or len(j(files))>12*1024*1024:raise BusinessError('附件最多9个，总体积不能超过12MB')
            for item in files:
                url=item.get('data','')
                if not (url.startswith('data:image/') or url.startswith('data:application/pdf;base64,') or url.startswith('/api/platform/attachments/')):raise BusinessError('附件仅支持图片、PDF及已有服务端资料')
            o['feedback']=f;actor=f.get('worker') or actor
        if action=='return':
            if not str(p.get('reason','')).strip():raise BusinessError('请填写退回原因')
            o['status']='已退回'
        if action=='approve' or (action=='feedback' and o.get('policy',{}).get('requireApproval') is False and (o.get('feedback') or {}).get('result') in ['正常','实施完成']):
            f=o.get('feedback') or {}
            if f.get('result') not in ['正常','实施完成']:raise BusinessError('异常实施反馈请先退回处理，不能审核完成')
            from flask import has_request_context,g
            u=user_by_id(c,row['service_id'])
            if o.get('businessType')=='迁移' and has_request_context() and getattr(g,'principal',None):
                import authorization
                authorization.assert_entity(c,g.principal,'workorder:feedback' if action=='feedback' else 'workorder:approve','clusters',u['clusterId'])
            o['status']='已完成';old=u['verifiedNode'];u.update(verifiedNode=f['node'] if u['placementMode']=='单节点' else 'NA',checkStatus='已校核',updatedAt=now(),controlled=f['controlled']=='是',adjustable=f['adjustable']=='是')
            h={'time':now(),'type':'工单审核同步','actor':actor,'remark':ident,'changes':[{'field':'校核后节点归属','key':'verifiedNode','before':old,'after':u['verifiedNode']}]};u.setdefault('history',[]).append(h);put_user(c,u);node_history_id=str(uuid.uuid4());c.execute('INSERT INTO node_history VALUES (?,?,?,?)',(node_history_id,u['id'],h['time'],j(h)))
            if o.get('businessType')=='迁移' and u['clusterId']!=o['clusterId']:
                target=next(s for s in payloads(c,'clusters') if s['id']==o['clusterId'])
                old_cluster=u['clusterName'];u.update(clusterId=target['id'],clusterName=target['name'],region=target['region'],zone=target['region'],domain=target['domain'],campus=target['campus'],centerId=target['centerId'],poolId=target['poolId'])
                u['poolName']=next((line['name'] for line in payloads(c,'pools') if line['id']==target['poolId']),target['poolId'])
                u['history'][-1]['changes'].append({'field':'所属集群','key':'clusterName','before':old_cluster,'after':target['name']});put_user(c,u)
                c.execute('UPDATE node_history SET payload=? WHERE id=?',(j(u['history'][-1]),node_history_id))
            profile=c.execute('SELECT payload FROM service_profiles WHERE service_id=?',(u['id'],)).fetchone();profile=json.loads(profile[0]) if profile else empty_profile(u)
            profile['clusterId']=u['clusterId']
            hist={'time':now(),'before':profile['currentType'],'after':f['loadType'],'original':profile['originalType'],'actor':actor,'notes':'工单审核同步 '+ident,'status':'已确认' if profile['originalType']==f['loadType'] else '已修正'}
            profile.update(currentType=f['loadType'],checkStatus=hist['status'],checkedAt=now(),reviewer=actor,reviewNotes=hist['notes'],history=[*profile.get('history',[]),hist]);put_profile(c,profile);c.execute('INSERT INTO profile_history VALUES (?,?,?,?)',(str(uuid.uuid4()),u['id'],now(),j(hist)))
        from flask import has_request_context,g
        if has_request_context() and getattr(g,'principal',None):actor=g.principal['name']
        labels={'assign':'分配工单','start':'开始实施','save':'保存反馈草稿','feedback':'提交运维反馈','approve':'审核通过并完成工单','return':'退回修改'}
        h={'time':now(),'actor':actor,'content':'提交反馈并按策略完成' if action=='feedback' and o['status']=='已完成' else labels[action],'result':p.get('reason') or o['status']};o.setdefault('records',[]).append(h)
        c.execute('UPDATE work_orders SET worker_id=?,status=?,payload=? WHERE id=?',(worker_id,o['status'],j(o),ident));c.execute('INSERT INTO work_order_history VALUES (?,?,?,?)',(str(uuid.uuid4()),ident,now(),j(h)));audit(c,'order.'+action,ident,actor,{**h,'beforeStatus':row['status'],'afterStatus':o['status']})
