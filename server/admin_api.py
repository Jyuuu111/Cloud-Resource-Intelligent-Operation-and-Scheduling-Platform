import copy,csv,io,json,time,uuid
from flask import Blueprint,jsonify,request,g,Response
from simulation import runtime as rt,forecasting as fc
import authorization as auth
import admin_domain as domain
from admin_health import ai_health,source_quality
blueprint=Blueprint('administration',__name__,url_prefix='/api/admin')
def body():
 b=request.get_json(silent=True)
 if not isinstance(b,dict):raise rt.BusinessError('请输入JSON对象')
 return b
def required(module,op='view'):
 p={'dataSources':'data:source' if op=='view' else 'data:'+op,'system':'system:monitor','roles':'role:'+op,'audit':'audit:'+op}.get(module,domain.MODULES.get(module,module)+':'+op);return auth.require(p)
def confirm(b):
 if b.get('confirmed') is not True or not str(b.get('reason','')).strip():raise rt.BusinessError('请确认操作并填写原因')
def bump(c):c.execute("UPDATE metadata SET value=? WHERE key='runtime_revision'",(str(rt.revision(c)+1),))
def visible_events(c,u):
 rows=[];a=auth.access(c,u,'audit:view')['clusters']
 for r in c.execute('SELECT * FROM admin_events ORDER BY time DESC,rowid DESC LIMIT 5000'):
  p=json.loads(r['payload'])
  if not auth.can(u,'audit:view') and r['actor_id']!=u['id']:continue
  if u['scope']['type']!='ALL' and r['actor_id']!=u['id'] and not (p.get('clusterIds') and set(p['clusterIds'])<=a):continue
  rows.append({'id':r['id'],'time':r['time'],'actorId':r['actor_id'],'actor':p['actor'],'module':r['module'],'action':r['action'],'result':r['result'],**p})
 return rows

def module_payload(c,module,u):
 if module=='audit':return {'title':'审计日志','rows':visible_events(c,u),'columns':[{'key':k,'label':v} for k,v in [('time','操作时间'),('actor','操作人'),('module','模块'),('action','操作类型'),('result','结果')]],'formFields':[],'rowActions':[]}
 if module=='system':return monitor(c)
 if module=='roles':return {'roles':list(auth.roles(c).values()),'services':rt.payloads(c,'auth_users') if u['scope']['type']=='ALL' else [x for x in rt.payloads(c,'auth_users') if x['id']==u['id']],'permissions':auth.PERMISSIONS,'regions':['晨曦分区','星河分区','远帆分区','流光分区'],'workers':rt.payloads(c,'workers'),'clusters':[s for s in rt.payloads(c,'clusters') if s['id'] in auth.access(c,u,'admin:access')['clusters']]}
 if module not in ['riskRules','dataSources','workorderRules']:raise rt.BusinessError('模块不存在',404)
 rows=[r for r in domain.config_rows(c,module) if domain.region_allowed(u,r)]
 if module=='dataSources':
  for row in rows:
   if row.get('quality') and row.get('类型')=='SQLite仿真库':
    row['quality']=source_quality(c,u,row);q=row['quality'];n=q['serviceCount'];row['缺失率']=f"{q['nodeMissingCount']/n*100:.2f}%" if n else '0%';row['重复率']=f"{q['duplicateUserIds']/n*100:.2f}%" if n else '0%'
 return {**domain.schema(module),'rows':rows,'simulation':True}
@blueprint.route('/modules/<module>',methods=['GET'])
def get_module(module):
 u=required(module)
 with rt.connection() as c:domain.ensure(c);return jsonify(module_payload(c,module,u))
@blueprint.route('/modules/<module>/save',methods=['POST'])
def save_module(module):
 b=body();confirm(b)
 with rt.LOCK,rt.connection() as c:
  domain.ensure(c);old=next((r for r in domain.config_rows(c,module) if str(r['id'])==str(b.get('id'))),None);u=required(module,'edit' if old else 'create');r=domain.save(c,module,b,u);bump(c);c.commit();return jsonify(r)
@blueprint.route('/modules/<module>/action',methods=['POST'])
def module_action(module):
 b=body();confirm(b)
 if module not in ['riskRules','dataSources','workorderRules']:raise rt.BusinessError('配置模块无效')
 action=b.get('action');permission='delete' if action=='删除' else 'edit';u=required(module,permission)
 if module=='dataSources' and action in ['测试连接','立即同步']:auth.require('data:sync')
 with rt.LOCK,rt.connection() as c:
  row=next((r for r in domain.config_rows(c,module) if str(r['id'])==str(b.get('id'))),None)
  if not row:raise rt.BusinessError('记录不存在',404)
  domain.editable(c,u,row)
  if b.get('version')!=row['version']:raise rt.BusinessError('记录版本已变化，请刷新',409)
  before=copy.deepcopy(row)
  if action=='删除':c.execute('DELETE FROM admin_configs WHERE module=? AND id=?',(module,str(row['id'])))
  elif action in ['启用','停用','暂停同步']:row['状态']='启用' if action=='启用' else '停用'
  elif module=='dataSources' and action in ['测试连接','立即同步']:
   if row['类型']!='SQLite仿真库':
    log={'time':rt.now(),'actor':u['name'],'action':action,'status':'失败','message':'外部采集接口未接入，未执行连接或同步'};row.setdefault('logs',[]).append(log);row['状态']='连接未接入';row['version']+=1;domain.put(c,module,row);auth.event(c,'数据源',action,result='失败',reason=log['message']);c.commit();raise rt.BusinessError('外部接口尚未接入；失败原因已写入同步日志，请刷新查看',422)
   if action=='立即同步' and row['状态']=='停用':raise rt.BusinessError('数据源已停用，请先启用')
   start=time.perf_counter();c.execute('SELECT 1').fetchone();quality=source_quality(c,u,row);missing=quality['nodeMissingCount'];duplicates=quality['duplicateUserIds'];count=quality['serviceCount']
   log={'time':rt.now(),'actor':u['name'],'action':action,'status':'真实连接检查通过' if action=='测试连接' else '模拟同步完成','message':f'仅检查本地仿真库，授权档案{count}条；节点归属缺失{missing}条；未连接外部采集系统。','durationMs':round((time.perf_counter()-start)*1000,2),'missing':missing,'duplicates':duplicates}
   row.update({'状态':'本地连接可用','缺失率':f'{missing/count*100:.2f}%' if count else '0%','重复率':f'{duplicates/count*100:.2f}%' if count else '0%','quality':quality,'logs':[*row.get('logs',[]),log][-100:]})
   if action=='立即同步':row['最后同步']=rt.now()
  else:raise rt.BusinessError('不支持的配置操作')
  if action!='删除':
   row.update(version=row['version']+1,updatedAt=rt.now());row.setdefault('history',[]).append({'time':rt.now(),'actor':u['name'],'action':action,'reason':b['reason'],'before':{k:v for k,v in before.items() if k not in ['history','logs']},'after':{k:v for k,v in row.items() if k not in ['history','logs']}});domain.put(c,module,row)
  auth.event(c,module,action,{k:v for k,v in before.items() if k not in ['history','logs']},{k:v for k,v in row.items() if k not in ['history','logs']} if action!='删除' else None,reason=b['reason']);bump(c);c.commit();return jsonify({'message':'操作已保存；本地仿真运行' if module=='dataSources' else '操作已保存','row':row})

@blueprint.route('/models',methods=['GET'])
def models():
 auth.require('model:view')
 with rt.connection() as c:domain.ensure(c);return jsonify({'models':domain.config_rows(c,'models'),'results':[r for r in domain.config_rows(c,'modelResults') if r.get('clusterId') in auth.access(c,g.principal,'model:view')['clusters']],'simulation':True})
@blueprint.route('/models/save',methods=['POST'])
def save_model():
 u=auth.require('model:edit');b=body();confirm(b)
 if u['scope']['type']!='ALL':raise rt.BusinessError('全局模型配置仅允许全局授权管理员修改',403)
 with rt.LOCK,rt.connection() as c:
  old=next((r for r in domain.config_rows(c,'models') if r['code']==b.get('code')),None)
  if not old:raise rt.BusinessError('模型不存在',404)
  if old['version']!=b.get('version'):raise rt.BusinessError('模型配置已更新，请刷新',409)
  r={**old,'params':b.get('params'),'adapter':b.get('adapter',old['adapter']),'version':old['version']+1,'updatedAt':rt.now()};domain.validate_model(r)
  if b.get('activate'):
   for model in domain.config_rows(c,'models'):model['enabled']=model['code']==r['code'];domain.put(c,'models',model)
   r['enabled']=True
  domain.put(c,'models',r);auth.event(c,'模型','切换模型' if b.get('activate') else '保存参数',old,r,reason=b['reason']);bump(c);c.commit();return jsonify(r)
@blueprint.route('/models/evaluate',methods=['POST'])
def evaluate_model():
 u=auth.require('model:run');b=body()
 with rt.LOCK,rt.connection() as c:
  model=next((r for r in domain.config_rows(c,'models') if r['code']==b.get('code')),None)
  if not model:raise rt.BusinessError('模型不存在',404)
  clusters=[s for s in rt.payloads(c,'clusters') if s['id'] in auth.access(c,u,'model:run')['clusters']]
  if not clusters:raise rt.BusinessError('没有授权集群可用于回测',403)
  day=rt.seed('dashboard')['meta']['asOf'];result=fc.evaluate(c,{'object':{'kind':'cluster','id':clusters[0]['id'],'name':clusters[0]['name']},'model':model['adapter'],'metric':'load','horizon':int(model['params']['predLen']),'start':day+'T00:00','end':day+'T23:00'})
  row={'id':str(uuid.uuid4()),'model':model['code']+'配置 / '+model['adapter']+'演示适配器','modelVersion':model['version'],'params':rt.j(model['params']),'dataTime':rt.now(),'mae':result['metrics']['mae'],'rmse':result['metrics']['rmse'],'mape':result['metrics']['mape'],'highRiskHits':'不适用','status':'基线回测，非训练模型成绩','evaluation':result,'clusterId':clusters[0]['id'],'actorId':u['id']};domain.put(c,'modelResults',row);auth.event(c,'模型','执行基线回测',after={'resultId':row['id'],'metrics':result['metrics'],'adapter':model['adapter']},cluster_ids=[clusters[0]['id']]);c.commit();return jsonify(row)

def valid_scope(c,scope):
 if not isinstance(scope,dict) or scope.get('type') not in ['ALL','REGIONS','CLUSTERS','SELF']:raise rt.BusinessError('数据范围类型无效')
 if not isinstance(scope.get('regionIds',[]),list) or not isinstance(scope.get('clusterIds',[]),list):raise rt.BusinessError('授权列表格式错误')
 if not set(scope.get('regionIds',[]))<={'晨曦分区','星河分区','远帆分区','流光分区'} or not set(scope.get('clusterIds',[]))<={s['id'] for s in rt.payloads(c,'clusters')}:raise rt.BusinessError('授权区域或集群不存在')
 if scope['type']=='REGIONS' and not scope.get('regionIds') or scope['type']=='CLUSTERS' and not scope.get('clusterIds'):raise rt.BusinessError('请选择至少一个授权区域或集群')
@blueprint.route('/roles/save',methods=['POST'])
def save_role():
 b=body();confirm(b);u=auth.require('role:edit')
 with rt.LOCK,rt.connection() as c:
  allroles=auth.roles(c);r=b.get('role') or {};old=allroles.get(r.get('code'));code=r.get('code','')
  if not old:auth.require('role:create')
  if not __import__('re').fullmatch('[A-Z][A-Z0-9_]{2,50}',code) or not str(r.get('name','')).strip():raise rt.BusinessError('角色代码或名称无效')
  if code in ['SYSTEM_ADMIN','EMERGENCY_SUPER_ADMIN'] and 'SYSTEM_ADMIN' not in u['roles']:raise rt.BusinessError('无权调整系统管理角色',403)
  if old and b.get('version')!=old['version']:raise rt.BusinessError('角色版本已变化',409)
  if not isinstance(r.get('permissions'),list) or not set(r['permissions'])<=set(auth.PERMISSIONS):raise rt.BusinessError('包含无效权限')
  if 'SYSTEM_ADMIN' not in u['roles'] and not set(r['permissions'])<=set(u['permissions'])|set((old or {}).get('permissions',[])):raise rt.BusinessError('不能授予超出授权能力的新增权限',403)
  valid_scope(c,r.get('scope'));status=r.get('status','启用')
  if status not in ['启用','停用']:raise rt.BusinessError('角色状态无效')
  if code=='SYSTEM_ADMIN' and (status!='启用' or set(r['permissions'])!=set(auth.PERMISSIONS) or r['scope']['type']!='ALL'):raise rt.BusinessError('保留系统管理员完整权限，避免锁死平台')
  r={**(old or {}),**{k:r[k] for k in ['code','name','permissions','scope']},'status':status,'version':(old or {}).get('version',0)+1,'layer':(old or {}).get('layer','L3'),'theme':(old or {}).get('theme','business'),'description':str(r.get('description',''))[:1000],'owner':(old or {}).get('owner','自定义职责'),'boundary':(old or {}).get('boundary','按功能权限与数据范围交集授权'),'tags':(old or {}).get('tags',[])}
  c.execute('INSERT OR REPLACE INTO auth_roles VALUES (?,?)',(code,rt.j(r)));auth.event(c,'权限','修改角色' if old else '新增角色',old,r,reason=b['reason']);bump(c);c.commit();return jsonify(r)
@blueprint.route('/roles/delete',methods=['POST'])
def delete_role():
 auth.require('role:delete');b=body();confirm(b)
 with rt.connection() as c:
  code=b.get('code')
  if code in auth.INIT_ROLES or any(code in x['roles'] for x in rt.payloads(c,'auth_users')):raise rt.BusinessError('内置角色或已绑定角色不能删除，请停用或先解除绑定')
  old=auth.roles(c).get(code)
  if not old:raise rt.BusinessError('角色不存在',404)
  c.execute('DELETE FROM auth_roles WHERE code=?',(code,));auth.event(c,'权限','删除角色',old,reason=b['reason']);bump(c);c.commit();return jsonify({'message':'已删除'})
@blueprint.route('/services/bind',methods=['POST'])
def bind_user():
 actor=auth.require('user:assign');b=body();confirm(b)
 if actor['scope']['type']!='ALL':raise rt.BusinessError('账号绑定仅支持全局授权管理员；区域账号不可扩大授权',403)
 with rt.LOCK,rt.connection() as c:
  row=c.execute('SELECT payload FROM auth_users WHERE id=?',(b.get('id'),)).fetchone()
  if not row:raise rt.BusinessError('账号不存在',404)
  old=json.loads(row[0]);newroles=b.get('roles',[])
  if old['version']!=b.get('version'):raise rt.BusinessError('账号授权已变化，请刷新',409)
  if not isinstance(newroles,list) or not newroles or not set(newroles)<=set(auth.roles(c)):raise rt.BusinessError('请选择有效角色')
  if 'SYSTEM_ADMIN' not in actor['roles'] and (old['id']==actor['id'] or any(r in ['SYSTEM_ADMIN','EMERGENCY_SUPER_ADMIN'] for r in old['roles']+newroles)):raise rt.BusinessError('不能调整本人或系统管理员的高权限绑定',403)
  valid_scope(c,b.get('scope'));worker=b.get('workerId',old.get('workerId'))
  if worker and not any(w['id']==worker for w in rt.payloads(c,'workers')):raise rt.BusinessError('关联实施人员不存在')
  updated={**old,'roles':newroles,'scope':b['scope'],'workerId':worker,'status':b.get('status','启用'),'version':old['version']+1}
  if updated['status'] not in ['启用','停用']:raise rt.BusinessError('账号状态无效')
  allusers=rt.payloads(c,'auth_users');allusers=[updated if x['id']==updated['id'] else x for x in allusers]
  if not any(x['status']=='启用' and 'SYSTEM_ADMIN' in x['roles'] and x['scope']['type']=='ALL' for x in allusers):raise rt.BusinessError('必须保留一个启用且具有全局范围的系统管理员')
  c.execute('UPDATE auth_users SET payload=? WHERE id=?',(rt.j(updated),updated['id']));auth.event(c,'权限','服务角色与范围绑定',old,updated,reason=b['reason']);bump(c);c.commit();return jsonify(updated)

def monitor(c,run=False):
 services=[('业务API','真实进程检查'),('SQLite运行库','真实数据库查询'),('同期预测服务','真实本地适配器检查'),('外部模型服务','未接入DailyBaseline/WeeklyBaseline训练服务')];rows=[]
 for name,label in services:
  if run or not c.execute('SELECT 1 FROM monitor_checks WHERE service=?',(name,)).fetchone():
   start=time.perf_counter();success=True;detail=label
   try:
    if name=='SQLite运行库':c.execute('SELECT 1 FROM services LIMIT 1').fetchone()
    elif name=='同期预测服务':
     if not c.execute('SELECT 1 FROM cluster_samples LIMIT 1').fetchone():raise ValueError('缺少资源负载采样')
    elif name=='外部模型服务':success=False
   except Exception as e:success=False;detail=str(e)
   c.execute('INSERT INTO monitor_checks VALUES (?,?,?,?,?,?)',(str(uuid.uuid4()),rt.now(),name,int(success),round((time.perf_counter()-start)*1000,3),detail))
  checks=[dict(x) for x in c.execute('SELECT * FROM monitor_checks WHERE service=? ORDER BY rowid DESC LIMIT 30',(name,))]
  if name=='业务API':
   observed=[dict(x) for x in c.execute("SELECT * FROM monitor_checks WHERE service='业务请求' ORDER BY rowid DESC LIMIT 30")]
   if observed:checks=observed
  last=checks[0];fails=0
  for check in checks:
   if check['success']:break
   fails+=1
  rows.append({'id':name,'服务':name,'状态':'正常' if last['success'] else '未接入' if name=='外部模型服务' else '异常','响应时间(ms)':last['elapsed'],'错误率':f"{sum(not x['success'] for x in checks)/len(checks)*100:.1f}%" if name!='外部模型服务' else '不适用','最近检查时间':last['time'],'连续失败次数':fails if name!='外部模型服务' else 0,'错误详情':last['detail'],'数据性质':'真实检查（本地仿真服务）' if name!='外部模型服务' else '未接入，无监控成绩','trend':list(reversed(checks))})
 ai=ai_health(c)
 rows.append({'id':'千问决策助手','服务':'千问决策助手','状态':ai['status'],'响应时间(ms)':ai['elapsedMs'],'错误率':str(ai['errorRate'])+'%' if ai['errorRate'] is not None else '不适用','最近检查时间':rt.now(),'连续失败次数':0,'错误详情':ai['detail'],'数据性质':'真实配置与调用记录 / '+ai['model'],'最近调用时间':ai['lastCallAt'],'已保存报告数':ai['reportCount'],'trend':[]})
 c.commit();return {'title':'系统监控','description':'本地业务服务执行真实检查；千问读取真实配置及调用记录；DailyBaseline/WeeklyBaseline训练服务仍单独标记未接入。','rows':rows,'columns':[{'key':k,'label':k} for k in ['服务','状态','响应时间(ms)','错误率','最近检查时间','连续失败次数','数据性质']],'rowActions':['重新检查'],'formFields':[]}
@blueprint.route('/monitor/retry',methods=['POST'])
def retry_monitor():
 auth.require('system:retry')
 with rt.connection() as c:r=monitor(c,True);auth.event(c,'监控','手动检查',after={'services':[{k:v for k,v in x.items() if k!='trend'} for x in r['rows']]});c.commit();return jsonify(r)
@blueprint.route('/dashboard',methods=['GET'])
def dashboard():
 u=auth.require('admin:dashboard')
 with rt.connection() as c:
  from view_api import meta,balance_view,order_scope,service_query
  alarms=balance_view(c)['records'] if auth.can(u,'risk:view') else [];m=domain.model_config(c);events=visible_events(c,u);pending=late=service_count=0
  if auth.can(u,'workorder:view'):
   where,args=order_scope(c)
   row=c.execute("SELECT SUM(o.status='待审核'),SUM(o.status='已超时' OR (o.status NOT IN ('已完成','已闭环') AND length(json_extract(o.payload,'$.deadline'))>=19 AND json_extract(o.payload,'$.deadline')<?)) FROM work_orders o WHERE "+where,[rt.now()]+args).fetchone();pending=row[0] or 0;late=row[1] or 0
  if auth.can(u,'data:view'):
   where,args=service_query(c,'data:view',{});service_count=c.execute('SELECT COUNT(*) FROM services s WHERE '+where,args).fetchone()[0]
  links=[{'title':'预测模型与参数','target':'/admin/models','permission':'model:view','description':'配置版本与明确标识的基线适配器','value':m['code']+' / v'+str(m['version'])},{'title':'风险策略','target':'/admin/risk-rules','permission':'risk:view','description':'阈值与风险分级版本','value':str(len(domain.config_rows(c,'riskRules')))+'项'},{'title':'基础数据维护','target':'/baselib','permission':'data:view','description':'集群服务、部署与节点归属校核','value':str(service_count)+'个服务'},{'title':'工单策略','target':'/admin/workorder-rules','permission':'workorder-rule:view','description':'处理时限、反馈与审核要求','value':str(len(domain.config_rows(c,'workorderRules')))+'项'}]
  groups=[{'title':'待处理告警','target':'/balance','permission':'risk:view','value':sum(r['status']!='已关闭' for r in alarms if r['kind']=='cluster')},{'title':'待审批工单','target':'/workorder?status=待审核','permission':'workorder:view','value':pending},{'title':'超时工单','target':'/workorder?overdue=1','permission':'workorder:view','value':late}]
  data={'environment':'后端仿真业务环境','currentModel':{'name':m['code']+'配置（基线演示）','version':str(m['version'])},'currentConfig':{'version':'业务版本 '+str(rt.revision(c))},'serviceStatus':'WARNING','statusCards':[{'label':'监测服务','value':'本地API在线','status':'success'},{'label':'预测服务','value':'同期统计基线在线','status':'warning'},{'label':'数据同步','value':'显式模拟读取','status':'warning'},*({'label':r['title'],'value':r['value'],'status':'warning','target':r['target']} for r in groups if auth.can(u,r['permission']))],'quickLinks':[r for r in links if auth.can(u,r['permission'])],'recentOperations':[{'title':e['module']+' · '+e['action'],'time':e['time'],'operator':e['actor']} for e in events[:6]],'recent':{key:[{'title':e['module']+' · '+e['action'],'time':e['time'],'operator':e['actor']} for e in events if e['module'] in modules][:4] for key,modules in [('models',['模型']),('risks',['风险策略']),('data',['数据源','业务操作','业务导出'])]},'recentAlerts':[],'recentTasks':[],'simulation':True}
  ai=ai_health(c);data['aiService']=ai
  has_samples=bool(c.execute('SELECT 1 FROM cluster_samples LIMIT 1').fetchone())
  data['serviceStatus']='NORMAL' if has_samples and ai['status']!='异常' else 'WARNING'
  data['statusCards'][1].update(value='同期基线可用' if has_samples else '缺少采样',status='success' if has_samples else 'warning')
  sources=[r for r in domain.config_rows(c,'dataSources') if domain.region_allowed(u,r)]
  if sources:data['statusCards'][2].update(value='本地连接可用' if any(r.get('状态')=='本地连接可用' for r in sources) else '本地连接待检查')
  if auth.can(u,'business:view'):data['quickLinks'].append({'title':'千问决策助手','target':'/','description':'读取真实配置与报告入库状态；查看简报不额外请求模型','value':ai['model']+' / '+ai['status']})
  data['dataAsOf']=meta(c)['asOf'];data['updatedAt']=rt.now()
  return jsonify({'code':0,'data':data})
@blueprint.route('/account',methods=['GET'])
def account():
 u=auth.require('account:view')
 with rt.connection() as c:logs=[e for e in visible_events(c,u) if e['actorId']==u['id']];return jsonify({'code':0,'data':{'profile':{**u,'avatarText':u['name'][:2],'roles':u['roleNames']},'security':{'phone':u.get('phone',''),'email':u.get('email',''),'activeDevices':c.execute('SELECT COUNT(*) FROM auth_sessions WHERE account_id=? AND expires>?',(u['id'],time.time())).fetchone()[0],'lastPasswordChangeAt':'查看认证审计'},'permissionGroups':[{'name':'当前功能权限','permissions':u['permissions']},{'name':'数据范围','permissions':[rt.j(u['scope'])]}],'auditLogs':[{'time':e['time'],'module':e['module'],'action':e['action'],'status':e['result']} for e in logs[:20]]}})
@blueprint.route('/audit/export',methods=['POST'])
def audit_export():
 u=auth.require('audit:export');b=body()
 with rt.connection() as c:
  rows=visible_events(c,u);rows=[r for r in rows if (not b.get('keyword') or b['keyword'] in rt.j(r)) and all(not b.get(k) or b[k] in str(r.get(k,'')) for k in ['actor','module','action','result']) and (not b.get('start') or r['time']>=b['start']) and (not b.get('end') or r['time']<=b['end']+' 23:59:59')];auth.event(c,'审计','导出日志',after={'count':len(rows)});c.commit();return csv_response(rows,[('time','操作时间'),('actor','操作人'),('module','模块'),('action','操作类型'),('result','执行结果'),('reason','原因'),('before','修改前'),('after','修改后')])
def csv_response(rows,fields):
 text=io.StringIO();writer=csv.writer(text);writer.writerow([label for _,label in fields])
 for row in rows:
  vals=[]
  for k,_ in fields:
   val=row.get(k,'');val=rt.j(val) if isinstance(val,(dict,list)) else str(val if val is not None else '')
   if val.startswith(('=','+','-','@')):val="'"+val
   vals.append(val)
  writer.writerow(vals)
 return Response('\ufeff'+text.getvalue(),mimetype='text/csv',headers={'Content-Disposition':'attachment; filename="cloudscope-export.csv"'})

def after_response(response):
 if not request.path.startswith('/api/') or not getattr(g,'principal',None):return response
 # High-volume read metrics belong in access logs/metrics, not a transactional
 # insert into the same database for every GET. Mutation audit is unchanged.
 if request.path.startswith('/api/platform/v2/') and request.method in ['GET','HEAD','OPTIONS']:return response
 try:
  with rt.connection() as c:
   if request.method not in ['GET','HEAD','OPTIONS'] and response.status_code>=400:
    message=(response.get_json(silent=True) or {}).get('message','请求失败');auth.event(c,'接口',request.path,result='失败',reason=message)
   if request.path.startswith('/api/platform'):
    c.execute('INSERT INTO monitor_checks VALUES (?,?,?,?,?,?)',(str(uuid.uuid4()),rt.now(),'业务请求',int(response.status_code<400),round((time.perf_counter()-g.started)*1000,3),request.path+' '+str(response.status_code)))
   c.commit()
 except Exception:pass
 return response

