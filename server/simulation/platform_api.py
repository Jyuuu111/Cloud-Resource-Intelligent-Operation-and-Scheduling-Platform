"""Mutable platform API. Seed snapshots remain separately available read-only."""
import json,uuid,sqlite3,math,statistics
from pathlib import Path
from flask import Blueprint,jsonify,request,send_file,g,Response
from . import runtime as rt
from . import forecasting as fc
blueprint=Blueprint('platform',__name__,url_prefix='/api/platform')
@blueprint.errorhandler(rt.BusinessError)
def business_error(e):return jsonify({'message':str(e)}),e.status
@blueprint.errorhandler(ValueError)
@blueprint.errorhandler(TypeError)
def format_error(e):return jsonify({'message':'参数类型或格式无效'}),400
@blueprint.errorhandler(sqlite3.IntegrityError)
def conflict(e):return jsonify({'message':'数据关联或唯一性冲突，请刷新后重试'}),409
@blueprint.before_request
def limit_body():
    if request.content_length and request.content_length>16*1024*1024:raise rt.BusinessError('单次请求不能超过16MB',413)

def body():
    data=request.get_json(silent=True)
    if not isinstance(data,dict):raise rt.BusinessError('请求必须为JSON对象')
    return data
def snapshot():
    with rt.connection() as c:
        if request.headers.get('X-CloudScope-Response')=='minimal':return jsonify({'revision':rt.revision(c)})
        c.execute('BEGIN');return jsonify(rt.snapshots(c))
@blueprint.route('/bootstrap',methods=['GET'])
def bootstrap():return snapshot()
@blueprint.route('/services',methods=['POST'])
def services():rt.save_users(body());return snapshot()
@blueprint.route('/profiles/review',methods=['POST'])
def profiles():rt.review_profile(body());return snapshot()
@blueprint.route('/alarms/action',methods=['POST'])
def alarms():rt.alarm_action(body());return snapshot()
@blueprint.route('/orders/action',methods=['POST'])
def orders():rt.order_action(body());return snapshot()

def intake_response(ids,cached):
    if request.headers.get('X-CloudScope-Response')=='minimal':
        with rt.connection() as c:return jsonify({'revision':rt.revision(c),'intake':{'ids':ids,'count':len(ids),'cached':cached}})
    with rt.connection() as c:data=rt.snapshots(c)
    data['intake']={'ids':ids,'count':len(ids),'cached':cached}
    return jsonify(data)

@blueprint.route('/orders/catalog',methods=['GET'])
def order_catalog():
    from order_intake import catalog
    return jsonify(catalog())

@blueprint.route('/orders/create',methods=['POST'])
@blueprint.route('/orders/import/commit',methods=['POST'])
def intake_orders():
    from order_intake import commit
    data=body()
    if request.path.endswith('/create') and not isinstance(data.get('record'),dict):raise rt.BusinessError('请填写工单记录')
    if request.path.endswith('/commit') and not isinstance(data.get('token'),str):raise rt.BusinessError('请先上传并预览文件')
    ids,cached=commit(data)
    return intake_response(ids,cached)

@blueprint.route('/orders/import/preview',methods=['POST'])
def preview_orders():
    from order_intake import preview
    file=request.files.get('file')
    if file is None or not file.filename:raise rt.BusinessError('请选择CSV或Excel工单清单')
    return jsonify(preview(file.filename,file.stream.read(4*1024*1024+1)))

@blueprint.route('/orders/template',methods=['GET'])
def order_template():
    import io
    from order_intake import catalog,FIELDS
    data=catalog();cluster=data['clusters'][0] if data['clusters'] else None
    if cluster is None:raise rt.BusinessError('当前范围没有可录入的集群',403)
    user=next((u for u in data['services'] if u['clusterId']==cluster['id']),None)
    sample={'externalId':'EXT-DEMO-001','businessType':'负载治理' if user else '部署','clusterId':cluster['id'],
            'serviceId':user['serviceId'] if user else 'NEW_DEMO_001','serviceName':user['serviceName'] if user else '示例服务',
            'placement':user['placementMode'] if user else '单节点','estimatedLoad':3,'level':'中','notes':'示例行，请按实际情况修改外部编号和业务内容'}
    if request.args.get('format')=='csv':return __import__('admin_api').csv_response([sample],FIELDS)
    from openpyxl import Workbook
    from openpyxl.styles import Font,PatternFill,Alignment
    book=Workbook();sheet=book.active;sheet.title='工单清单'
    sheet.append([label for _,label in FIELDS]);sheet.append([sample.get(key,'') for key,_ in FIELDS]);sheet.freeze_panes='A2'
    for cell in sheet[1]:cell.fill=PatternFill('solid',fgColor='173F61');cell.font=Font(color='FFFFFF',bold=True);cell.alignment=Alignment(vertical='center')
    for column in ['A','C','D','K']:sheet.column_dimensions[column].width=25
    for column in ['B','E','F','G','H','L']:sheet.column_dimensions[column].width=20
    for column in ['I','J']:sheet.column_dimensions[column].width=40
    for column in [1,3,4,11]:
        for row in range(2,502):sheet.cell(row,column).number_format='@'
    stream=io.BytesIO();book.save(stream);book.close();stream.seek(0)
    return send_file(stream,as_attachment=True,download_name='工单导入模板.xlsx',mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
@blueprint.route('/forecast',methods=['POST'])
def forecast():
    with rt.connection() as c:return jsonify(fc.forecast(c,body()))
@blueprint.route('/evaluate',methods=['POST'])
def evaluate():
    with rt.connection() as c:return jsonify(fc.evaluate(c,body()))
@blueprint.route('/business/predict',methods=['POST'])
def predict():
    with rt.LOCK,rt.connection() as c:
        b=body();rt.expect_revision(c,b);result=fc.business(c,b);result['actorId']=g.principal['id'];c.execute('INSERT INTO forecast_runs VALUES (?,?,?)',(result['id'],rt.revision(c),rt.j(result)));c.commit();return jsonify(result)
@blueprint.route('/business/runs/<ident>',methods=['GET'])
def saved_business_run(ident):
    with rt.connection() as c:return jsonify(fc.load_run(c,ident))
@blueprint.route('/business/recommend',methods=['POST'])
def recommend():
    with rt.connection() as c:return jsonify(fc.recommend(c,fc.load_run(c,body().get('runId'))))
@blueprint.route('/business/order',methods=['POST'])
def create_order():
    b=body();runid=b.get('runId');order_id=None
    with rt.mutation(b) as c:
        for existing in rt.payloads(c,'work_orders'):
            if existing.get('forecastId')==runid or any(f.get('id')==runid for f in existing.get('forecastLinks',[])):
                return jsonify({'id':existing['id'],'alreadyLinked':True})
        result=fc.load_run(c,runid);recommendation=fc.recommend(c,result);chosen=recommendation['best'];f=result['input'];target=result['target']
        if not chosen['feasible']:raise rt.BusinessError('没有满足容量约束的方案，不能生成工单')
        link={'id':runid,'predictedAt':result['predictedAt'],'business':f,'recommendedNode':chosen['node'],'reason':recommendation['reason'],'comparison':chosen['result']['comparison']};actor='平台预测服务'
        if b.get('associateId'):
            row=c.execute('SELECT * FROM work_orders WHERE id=?',(b['associateId'],)).fetchone()
            if not row:raise rt.BusinessError('关联工单不存在')
            order=json.loads(row['payload'])
            if order['serviceId']!=f['serviceId'] or row['cluster_id']!=target['id'] or order['businessType']!=f['type'] or order['status'] in ['已完成','已闭环']:raise rt.BusinessError('关联工单的服务、集群、业务类型不匹配或已完成')
            order.setdefault('forecastLinks',[]).append(link);order_id=order['id'];h={'time':rt.now(),'actor':actor,'content':'关联动态预测','result':recommendation['reason']};order.setdefault('records',[]).append(h);c.execute('UPDATE work_orders SET payload=? WHERE id=?',(rt.j(order),order_id))
        else:
            user=next((u for u in rt.active_users(c) if u['serviceId']==f['serviceId']),None)
            if not user:
                if f['type']!='部署':raise rt.BusinessError('存量服务不存在')
                user={'id':str(uuid.uuid4()),'serviceId':f['serviceId'],'serviceName':f['serviceName'],'clusterId':target['id'],'clusterName':target['name'],'region':target['region'],'zone':target['region'],'campus':target['campus'],'domain':target['domain'],'centerId':target['centerId'],'poolId':target['poolId'],'placementMode':f['placement'],'originalNode':'UNKNOWN','verifiedNode':'UNKNOWN','source':'动态业务申请','checkStatus':'待校核','notes':'预测生成的部署服务档案，尚未运维核实','history':[],'assetId':'NEW-'+str(uuid.uuid4()),'createdAt':rt.now(),'updatedAt':rt.now(),'serviceType':'未分类','usageCategory':'未分类','controlled':False,'adjustable':False}
                rt.validate_user(c,user);c.execute('INSERT INTO services VALUES (?,?,?,?,?,?,?)',(user['id'],user['clusterId'],user['assetId'],user['placementMode'],user['originalNode'],user['verifiedNode'],rt.j(user)));rt.put_profile(c,rt.empty_profile(user))
                entry={'time':rt.now(),'type':'新增','actor':actor,'remark':'动态预测生成档案','changes':[{'field':'服务编号','key':'serviceId','before':'—','after':user['serviceId']}]};user['history']=[entry];rt.put_user(c,user);c.execute('INSERT INTO node_history VALUES (?,?,?,?)',(str(uuid.uuid4()),user['id'],rt.now(),rt.j(entry)))
            order_id='GD'+rt.now()[:10].replace('-','')+'-'+uuid.uuid4().hex[:8].upper();idx=chosen['result']['comparison']['afterSummary']['peakIndex'];h={'time':rt.now(),'actor':actor,'content':'工单生成','result':'由后端预测推荐生成，待派单'}
            order={'id':order_id,'source':'dynamic-forecast','createdBy':g.principal['id'],'forecastId':runid,'businessType':f['type'],'type':'资源变更接入','serviceKey':user['id'],'serviceId':f['serviceId'],'serviceName':f['serviceName'],'clusterId':target['id'],'cluster':target['name'],'address':'尚未提供运维地址','placement':f['placement'],'originalNode':f.get('originalNode') or None,'actualNode':None,'estimatedLoad':result['deltaRated'],'level':'高' if chosen['result']['comparison']['maxRate']>80 else '中','status':'待派单','worker':'','createdAt':rt.now(),'deadline':str(fc.date(rt.now())+fc.timedelta(hours=24)),'loads':result['before'][idx],'loadRates':result['comparison']['beforeRates'],'recommendation':{'node':chosen['node'],'reason':recommendation['reason'],'predicted':chosen['result']['after'][idx]},'forecastLinks':[link],'records':[h]}
            from admin_domain import apply_order_policy
            apply_order_policy(c,order,target['region'])
            c.execute('INSERT INTO work_orders VALUES (?,?,?,?,?,?,?,?)',(order_id,user['id'],target['id'],None,None,f['type'],'待派单',rt.j(order)))
        c.execute('INSERT INTO work_order_history VALUES (?,?,?,?)',(str(uuid.uuid4()),order_id,rt.now(),rt.j(h)));rt.audit(c,'order.from_forecast',order_id,actor,link)
    return jsonify({'id':order_id})
@blueprint.route('/attachments/<ident>',methods=['GET'])
def attachment(ident):
    with rt.connection() as c:
        row=c.execute('SELECT payload FROM attachments WHERE id=?',(ident,)).fetchone()
        if not row:raise rt.BusinessError('附件不存在',404)
        info=json.loads(row[0]);root=rt.seed_folder().resolve();path=(root/info['path']).resolve()
        if root not in path.parents or not path.is_file():raise rt.BusinessError('附件不可用',404)
        return send_file(str(path),as_attachment=True)
@blueprint.route('/capacity/services',methods=['GET'])
def capacity_users():
    with rt.connection() as c:return jsonify([{'serviceKey':u['id'],'label':u['serviceName']+'｜'+u['serviceId'],'serviceName':u['serviceName'],'serviceId':u['serviceId'],'dataDate':rt.seed('dashboard')['meta']['asOf']} for u in rt.active_users(c) if u['id'] in __import__('authorization').access(c,g.principal,'profile:view')['services']])
@blueprint.route('/capacity/<ident>',methods=['GET'])
def capacity_detail(ident):
    with rt.connection() as c:
        u=rt.user_by_id(c,ident);day=rt.seed('dashboard')['meta']['asOf'];rows=list(c.execute('SELECT substr(time,12,2) hour,AVG(latency_a_ms) latency_a_ms,AVG(latency_b_ms) latency_b_ms,AVG(latency_c_ms) latency_c_ms,AVG(util_a_pct) util_a_pct,AVG(util_b_pct) util_b_pct,AVG(util_c_pct) util_c_pct FROM service_samples WHERE service_id=? AND time LIKE ? GROUP BY substr(time,12,2)',(ident,day+'%')))
        if not rows:return jsonify(None)
        fields={'serviceName':u['serviceName'],'serviceId':u['serviceId'],'assetId':u['assetId'],'domain':u['domain'],'campus':u['campus'],'zone':u['region'],'clusterName':u['clusterName'],'terminalType':'仿真采样','samplingTier':'常规','placementMode':u['placementMode'],'poolName':u['poolName'],'declaredCapacity':None,'dataDate':day,'collectionInterval':60}
        return jsonify({**fields,'serviceKey':ident,'baseInfo':fields,'cpuSeries':[r['cpu_used'] for r in c.execute('SELECT AVG(cpu_used) cpu_used FROM service_samples WHERE service_id=? AND time LIKE ? GROUP BY substr(time,12,2) ORDER BY substr(time,12,2)',(ident,day+'%'))],'nodes':{p:{'latency':[r['latency_'+p.lower()+'_ms'] for r in rows],'utilization':[r['util_'+p.lower()+'_pct'] for r in rows]} for p in fc.P},'quality':{'nodeComplete':True,'completenessRate':100},'recommendation':{'currentCapacity':None,'recommendedCapacity':None,'recommendedRange':None,'confidence':None,'decision':'缺少申报容量资料，待核实','clusterName':'未进行聚类'}})

def balance_export_row(row,points):
 # Match the page: average each 96-point node block first, then calculate imbalance.
 rounded=lambda value:math.floor(value*100+.5)/100
 values=[];peaks=[];samples=row.get('samples',[])
 for start in range(0,96,96//points):
  block=samples[start:start+96//points];nodes=[]
  for node in range(3):
   numbers=[s.get('nodes',[])[node] if len(s.get('nodes',[]))>node else None for s in block]
   valid=len(numbers)==96//points and all(type(v) in [int,float] and math.isfinite(v) and v>=0 for v in numbers)
   nodes.append(rounded(sum(numbers)/len(numbers)) if valid else None)
  valid=all(v is not None for v in nodes)
  values.append(rounded((max(nodes)-min(nodes))/max(nodes)*100) if valid and max(nodes)>0 else None)
  if valid:peaks.append(max(nodes))
 observed=[v for v in values if v is not None]
 raw=[s.get('balance') for s in samples if type(s.get('balance')) in [int,float] and math.isfinite(s['balance'])]
 duration=row.get('duration')
 if duration is None:duration=sum(v>=20 for v in raw)*.25 if raw else None
 return {**row,'points':points,'current':values[-1],'max':max(observed) if observed else None,
         'mean':rounded(statistics.mean(observed)) if observed else None,'median':rounded(statistics.median(observed)) if observed else None,
         'peak':max(peaks) if peaks else None,'duration':duration}

@blueprint.route('/export',methods=['POST'])
def export_business():
 if request.headers.get('X-CloudScope-Response')=='minimal':
  from view_api import export_csv
  return export_csv(body())
 import authorization as auth
 from admin_api import csv_response
 b=body();module=b.get('module');settings={'baselib':('data:export','services','records'),'profile':('profile:export','services','records'),'balance':('risk:export','clusters','records'),'workorder':('workorder:export','orders','orders'),'riskServices':('data:export','services','riskServices')}
 if module not in settings:raise rt.BusinessError('导出模块无效')
 permission,kind,key=settings[module];u=auth.require(permission)
 with rt.connection() as c:
  snapshot=rt.snapshots(c);page='dynamic' if module=='riskServices' else module;rows=snapshot['pages'][page][key];a=auth.access(c,u,permission);allowed=set(a[kind])
  if module=='balance':allowed|={l['id'] for l in rt.payloads(c,'pools') if all(s['id'] in a['clusters'] for s in rt.payloads(c,'clusters') if s['poolId']==l['id'])}
  ids=b.get('ids')
  if not isinstance(ids,list) or len(ids)>10000 or any(not isinstance(x,str) for x in ids):raise rt.BusinessError('请选择有效导出记录，单次最多10000条')
  if not set(ids)<=allowed:raise rt.BusinessError('导出包含未授权记录',403)
  rows=[r for r in rows if r['id'] in set(ids)]
  if module=='balance':
   points=b.get('points',24)
   if type(points) is not int or points not in [24,48,96]:raise rt.BusinessError('采样粒度必须为24、48或96点')
   rows=[balance_export_row(r,points) for r in rows]
  fields={'baselib':[('serviceId','服务编号'),('serviceName','服务名称'),('region','所属区域'),('clusterName','集群名称'),('placementMode','部署类型'),('originalNode','原始接入节点归属'),('verifiedNode','校核后节点归属'),('source','数据来源'),('checkStatus','校核状态'),('updatedAt','更新时间')],
   'profile':[('serviceId','服务编号'),('serviceName','服务名称'),('clusterName','集群'),('originalType','原始识别'),('currentType','人工分类'),('features','资源负载特征'),('checkStatus','校验状态'),('reviewer','校验人'),('reviewNotes','校验说明')],
    'balance':[('alarmId','告警编号'),('clusterName','集群'),('poolName','资源池'),('region','所属区域'),('points','采样点数'),('current','当前负载偏斜度(%)'),('max','最大负载偏斜度(%)'),('mean','平均负载偏斜度(%)'),('median','负载偏斜度中位数(%)'),('peak','三节点CPU利用率尖峰值(%)'),('first','首次发生时间'),('last','最近发生时间'),('duration','异常累计时长(h)'),('risk','风险等级'),('status','状态'),('owner','负责人'),('maintenance','处置记录'),('followup','回访记录'),('closure','关闭记录')],
   'workorder':[('id','工单编号'),('businessType','业务类型'),('serviceId','服务编号'),('cluster','集群'),('placement','部署类型'),('recommendation','推荐结果'),('actualNode','实际节点归属'),('worker','负责人'),('status','状态'),('createdAt','创建时间')],
   'riskServices':[('serviceId','服务编号'),('serviceName','服务名称'),('clusterName','集群'),('placementMode','部署类型'),('node','节点归属'),('riskLevel','风险等级'),('balanceDegree','集群负载偏斜度')]}[module]
  auth.event(c,'业务导出',module,after={'ids':ids,'count':len(rows)},cluster_ids={r.get('clusterId',r['id']) for r in rows});c.commit();return csv_response(rows,fields)
