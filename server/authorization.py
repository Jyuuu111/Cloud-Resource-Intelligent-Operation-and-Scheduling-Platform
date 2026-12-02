"""Server-side sessions, function permissions and scoped authorization."""
import hashlib,json,os,secrets,socket,time,uuid
from datetime import datetime,timedelta
from pathlib import Path
from flask import Blueprint,request,g,has_request_context,jsonify
from werkzeug.security import generate_password_hash,check_password_hash
from simulation import runtime as rt
bp=Blueprint('authorization',__name__,url_prefix='/api/auth')
PERMISSIONS=['admin:access','admin:dashboard','account:view','model:view','model:edit','model:run','risk:view','risk:create','risk:edit','risk:delete','data:view','data:create','data:edit','data:delete','data:import','data:export','data:source','data:sync','workorder-rule:view','workorder-rule:create','workorder-rule:edit','workorder-rule:delete','role:view','role:create','role:edit','role:delete','user:assign','audit:view','audit:export','system:monitor','system:retry','business:view','dynamic:view','dynamic:run','dynamic:create','profile:view','profile:edit','profile:export','workorder:view','workorder:create','workorder:assign','workorder:feedback','workorder:approve','workorder:export','risk:export']
READ=['business:view','data:view','risk:view','dynamic:view','profile:view','workorder:view','account:view']
INIT_ROLES={
 'SYSTEM_ADMIN':PERMISSIONS,
 'EMERGENCY_SUPER_ADMIN':PERMISSIONS,
 'PERMISSION_SECURITY_ADMIN':['admin:access','admin:dashboard','role:view','role:create','role:edit','role:delete','user:assign','audit:view','audit:export','account:view'],
 'AUDITOR':['admin:access','admin:dashboard','audit:view','audit:export','account:view']+READ,
 'MODEL_STRATEGY_ADMIN':['admin:access','admin:dashboard','model:view','model:edit','model:run','risk:view','risk:create','risk:edit','risk:delete','dynamic:view','dynamic:run','account:view','business:view'],
 'DATA_ADMIN':['admin:access','admin:dashboard','data:view','data:create','data:edit','data:delete','data:import','data:export','data:source','data:sync','account:view','business:view'],
 'OPS_ADMIN':['admin:access','admin:dashboard','system:monitor','system:retry','risk:view','risk:edit','risk:export','workorder-rule:view','workorder-rule:create','workorder-rule:edit','workorder-rule:delete','workorder:view','workorder:assign','account:view','business:view'],
 'BUSINESS_ANALYST':READ+['dynamic:run','dynamic:create','profile:edit','profile:export','data:export','risk:export','workorder:create','workorder:export'],
 'BUSINESS_APPROVER':READ+['workorder:approve'],
 'WORKORDER_HANDLER':['business:view','workorder:view','workorder:feedback','account:view']}
_lock=rt.LOCK

def ensure(c):
 c.execute('CREATE TABLE IF NOT EXISTS auth_roles(code TEXT PRIMARY KEY,payload TEXT NOT NULL)')
 c.execute('CREATE TABLE IF NOT EXISTS auth_users(id TEXT PRIMARY KEY,username TEXT UNIQUE,password TEXT NOT NULL,payload TEXT NOT NULL)')
 c.execute('CREATE TABLE IF NOT EXISTS auth_sessions(token_hash TEXT PRIMARY KEY,account_id TEXT,expires REAL)')
 c.execute('CREATE TABLE IF NOT EXISTS admin_configs(module TEXT,id TEXT,payload TEXT,PRIMARY KEY(module,id))')
 c.execute('CREATE TABLE IF NOT EXISTS admin_events(id TEXT PRIMARY KEY,time TEXT,actor_id TEXT,module TEXT,action TEXT,result TEXT,payload TEXT)')
 c.execute('CREATE TABLE IF NOT EXISTS monitor_checks(id TEXT PRIMARY KEY,time TEXT,service TEXT,success INTEGER,elapsed REAL,detail TEXT)')
 if c.execute('SELECT 1 FROM auth_roles LIMIT 1').fetchone():return
 meta=json.loads((Path(__file__).parent/'admin_seed.json').read_text(encoding='utf-8'));roles={r['code']:r for r in meta['roles']['roleCards']}
 roles['SYSTEM_ADMIN']={'code':'SYSTEM_ADMIN','name':'系统管理员','layer':'L1','level':'平台管理','theme':'security','description':'统一平台配置与授权管理','owner':'平台管理','boundary':'高权限操作须确认并审计','tags':['平台管理'],'envScope':'演示环境'}
 for code,permissions in INIT_ROLES.items():
  r={**roles[code],'permissions':permissions,'scope':{'type':'SELF' if code=='WORKORDER_HANDLER' else 'ALL','regionIds':[],'clusterIds':[]},'status':'启用','version':1};c.execute('INSERT INTO auth_roles VALUES (?,?)',(code,rt.j(r)))
 workers=rt.payloads(c,'workers');accounts=[('admin','系统管理员','SYSTEM_ADMIN','ALL',[]),('zone_admin','晨曦分区数据管理员','DATA_ADMIN','REGIONS',['晨曦分区']),('analyst','晨曦分区业务分析员','BUSINESS_ANALYST','REGIONS',['晨曦分区']),('approver','晨曦分区业务审批员','BUSINESS_APPROVER','REGIONS',['晨曦分区']),('handler','运维工单处理员','WORKORDER_HANDLER','SELF',[]),('auditor','审计员','AUDITOR','ALL',[]),('security','权限安全管理员','PERMISSION_SECURITY_ADMIN','ALL',[])]
 for username,name,role,scope,regions in accounts:
  u={'id':'AUTH-'+username,'username':username,'name':name,'roles':[role],'status':'启用','organization':'CLOUDSCOPE 演示运营中心','region':','.join(regions) or '按授权范围','scope':{'type':scope,'regionIds':regions,'clusterIds':[]},'workerId':workers[0]['id'] if username=='handler' and workers else None,'createdAt':rt.now(),'version':1,'phone':'','email':''}
  password=os.environ.get('CLOUDSCOPE_INITIAL_ADMIN_PASSWORD','CloudScopeDemo!2026') if username=='admin' else 'CloudScopeDemo!2026'
  c.execute('INSERT INTO auth_users VALUES (?,?,?,?)',(u['id'],username,generate_password_hash(password),rt.j(u)))
 c.commit()

_initialized=set()
def initialize():
 path=rt.ensure_database();key=(str(path),path.stat().st_ino)
 if key in _initialized:return
 with _lock:
  if key in _initialized:return
  with rt.connection() as c:
   ensure(c)
   from admin_domain import ensure as ensure_admin
   ensure_admin(c)
   from read_models import prepare
   prepare(c)
  _initialized.add(key)

def roles(c):return {r['code']:r for r in rt.payloads(c,'auth_roles')}
def public_user(c,u):
 rs=roles(c);active=[rs[r] for r in u['roles'] if r in rs and rs[r]['status']=='启用'];return {**u,'permissions':sorted(set(p for r in active for p in r['permissions'])),'roleNames':[r['name'] for r in active],'dataScope':u['scope']}
def current(c):
 token=request.cookies.get('cloudscope_session','')
 if request.headers.get('Authorization','').startswith('Bearer '):token=request.headers['Authorization'][7:]
 row=c.execute('SELECT u.payload FROM auth_sessions s JOIN auth_users u ON u.id=s.account_id WHERE s.token_hash=? AND s.expires>?',(hashlib.sha256(token.encode()).hexdigest(),time.time())).fetchone()
 if not row:return None
 u=json.loads(row[0]);return public_user(c,u) if u['status']=='启用' else None

def can(u,permission):return bool(u and permission in u.get('permissions',[]))
def require(permission):
 u=getattr(g,'principal',None)
 if not u:raise rt.BusinessError('请先登录，当前会话无效或已过期',401)
 if not can(u,permission):raise rt.BusinessError('没有执行此操作的功能权限：'+permission,403)
 return u

def _cluster_set(scope,clusters):
 kind=scope.get('type')
 if kind=='ALL':return {s['id'] for s in clusters}
 if kind=='REGIONS':return {s['id'] for s in clusters if s['region'] in scope.get('regionIds',[])}
 if kind=='CLUSTERS':return {s['id'] for s in clusters if s['id'] in scope.get('clusterIds',[])}
 return set()
def access(c,u,permission):
 clusters=rt.payloads(c,'clusters');services=rt.active_users(c);orders=rt.payloads(c,'work_orders');rs=roles(c);bound=u['scope'];upper=_cluster_set(bound,clusters);allowed=set();own=False
 for code in u['roles']:
  r=rs.get(code)
  if not r or r['status']!='启用' or permission not in r['permissions']:continue
  if r['scope']['type']=='SELF' or bound['type']=='SELF':own=True
  else:allowed|=_cluster_set(r['scope'],clusters)&upper
 own_orders={o['id'] for o in orders if o.get('workerId')==u.get('workerId') and u.get('workerId') or o.get('createdBy')==u['id']} if own else set()
 if own and bound['type']!='SELF':own_orders={o['id'] for o in orders if o['id'] in own_orders and o['clusterId'] in upper}
 order_ids={o['id'] for o in orders if o['clusterId'] in allowed}|own_orders
 service_ids={x['id'] for x in services if x['clusterId'] in allowed}|{o['serviceKey'] for o in orders if o['id'] in own_orders}
 return {'clusters':allowed,'services':service_ids,'orders':order_ids}
def assert_entity(c,u,permission,kind,ident):
 a=access(c,u,permission)
 if ident not in a[kind]:raise rt.BusinessError('该记录不在当前服务的授权数据范围内',403)

def event(c,module,action,before=None,after=None,result='成功',reason='',cluster_ids=None,actor=None):
 u=actor or (getattr(g,'principal',None) if has_request_context() else None) or {'id':'SYSTEM','name':'系统'}
 module={'riskRules':'风险策略','dataSources':'数据源','workorderRules':'工单策略','roles':'角色权限'}.get(module,module)
 payload={'actor':u.get('name',u['id']),'before':before,'after':after,'reason':reason,'clusterIds':list(cluster_ids or []),'simulation':True}
 c.execute('INSERT INTO admin_events VALUES (?,?,?,?,?,?,?)',(str(uuid.uuid4()),rt.now(),u['id'],module,action,result,rt.j(payload)))

def allowed_origins():
 # Explicit deployment configuration replaces development defaults.
 configured=os.environ.get('CLOUDSCOPE_ALLOWED_ORIGINS')
 if configured is not None:return {v.strip().rstrip('/') for v in configured.split(',') if v.strip()}
 hosts={'localhost','127.0.0.1','[::1]'}
 try:
  hosts.update(socket.gethostbyname_ex(socket.gethostname())[2])
 except OSError:pass
 # Vue CLI falls back to 8081 when 8080 is occupied. Only this machine's
 # frontend addresses are allowed; no arbitrary private-network origins.
 return {'http://%s:%s'%(host,port) for host in hosts for port in (8082,)}

def enforce():
 if not request.path.startswith('/api/'):return
 g.started=time.perf_counter()
 initialize()
 with rt.connection() as c:
  g.principal=current(c)
  if request.method not in ['GET','HEAD','OPTIONS']:
   origin=request.headers.get('Origin')
   if origin and origin.rstrip('/') not in {request.host_url.rstrip('/'),*allowed_origins()}:raise rt.BusinessError('不允许跨来源修改请求',403)
  if request.path in ['/api/auth/login','/api/auth/register']:return
  if not g.principal:raise rt.BusinessError('请登录后访问业务服务',401)
  if request.path.startswith('/api/platform'):
   enforce_platform(c,g.principal)
  elif request.path.startswith('/api/ai/'):
   require('business:view')
  elif not request.path.startswith(('/api/auth','/api/admin')):
   # Legacy and seed endpoints expose a different, unscoped database. Restrict them to the platform administrator.
   if not can(g.principal,'admin:access') or g.principal['scope']['type']!='ALL' or 'SYSTEM_ADMIN' not in g.principal['roles']:raise rt.BusinessError('旧版和种子接口仅供全局系统管理员使用，请使用授权业务接口',403)

def enforce_platform(c,u):
 path=request.path[len('/api/platform'):];b=request.get_json(silent=True) or {}
 if path=='/bootstrap':require('business:view');return
 if path.startswith('/v2/'):
  if request.method!='GET':raise rt.BusinessError('按需查询接口只支持GET',405)
  # Each v2 handler enforces its own module permission and SQL data scope.
  return
 if path in ['/orders/catalog','/orders/template','/orders/create','/orders/import/preview','/orders/import/commit']:
  require('workorder:create');return
 if path=='/services':
  old={r['id']:r for r in rt.payloads(c,'services')}
  for r in b.get('upserts',[]):
   if not isinstance(r,dict):raise rt.BusinessError('服务格式无效')
   permission='data:edit' if r.get('id') in old else 'data:create';require(permission)
   if any(h.get('type')=='批量导入' for h in r.get('history',[])[-1:]):require('data:import')
   if r.get('id') in old:assert_entity(c,u,permission,'services',r['id'])
   cluster=next((s for s in rt.payloads(c,'clusters') if s['name']==r.get('clusterName')),None)
   if not cluster or cluster['id'] not in access(c,u,permission)['clusters']:raise rt.BusinessError('目标集群超出授权范围',403)
   r['history']=[{'actor':u['name'],'type':(r.get('history') or [{}])[-1].get('type','编辑'),'remark':(r.get('history') or [{}])[-1].get('remark','')}]
  for ident in b.get('deletedIds',[]):require('data:delete');assert_entity(c,u,'data:delete','services',ident)
  return
 if path=='/profiles/review':require('profile:edit');assert_entity(c,u,'profile:edit','services',b.get('id'));b['actor']=u['name'];return
 if path=='/alarms/action':
  require('risk:edit');ident=b.get('id');a=access(c,u,'risk:edit');ss=rt.payloads(c,'clusters')
  if ident not in a['clusters'] and not (any(l['id']==ident for l in rt.payloads(c,'pools')) and all(s['id'] in a['clusters'] for s in ss if s['poolId']==ident)):raise rt.BusinessError('告警超出授权范围',403)
  b['actor']=u['name'];return
 if path=='/orders/action':
  p='workorder:approve' if b.get('action') in ['approve','return'] else 'workorder:assign' if b.get('action')=='assign' else 'workorder:feedback';require(p);assert_entity(c,u,p,'orders',b.get('id'))
  if b.get('action')=='approve':
   order=next(o for o in rt.payloads(c,'work_orders') if o['id']==b['id'])
   if order.get('businessType')=='迁移':
    source=rt.user_by_id(c,order['serviceKey']);assert_entity(c,u,'workorder:approve','clusters',source['clusterId'])
   if order.get('createdBy')==u['id'] and 'SYSTEM_ADMIN' not in u['roles']:raise rt.BusinessError('不能审批自己发起的工单',403)
  return
 if path in ['/forecast','/evaluate','/business/predict']:
  require('dynamic:run');obj=b.get('object') or {};a=access(c,u,'dynamic:run')
  if path=='/business/predict':
   f=b.get('form') or {};assert_entity(c,u,'dynamic:run','clusters',f.get('clusterId'))
   if f.get('type')=='迁移':assert_entity(c,u,'dynamic:run','clusters',f.get('sourceClusterId'))
  else:
   kind=obj.get('kind');ident=obj.get('id')
   if kind in ['cluster','service','order']:assert_entity(c,u,'dynamic:run',{'cluster':'clusters','service':'services','order':'orders'}[kind],ident)
   elif kind=='pool':
    members=[s for s in rt.payloads(c,'clusters') if s['poolId']==ident]
    if not members or any(s['id'] not in a['clusters'] for s in members):raise rt.BusinessError('资源池包含未授权集群',403)
   elif kind not in ['all','campus','zone']:raise rt.BusinessError('评估对象无效')
  return
 if path.startswith('/business/runs/'):
  require('dynamic:run')
  from simulation.forecasting import load_run
  run=load_run(c,path.rsplit('/',1)[-1]);assert_entity(c,u,'dynamic:run','clusters',run['target']['id'])
  if run.get('source'):assert_entity(c,u,'dynamic:run','clusters',run['source']['cluster']['id'])
  if run.get('actorId')!=u['id'] and 'SYSTEM_ADMIN' not in u['roles']:raise rt.BusinessError('不能读取其他服务的预测结果',403)
  return
 if path in ['/business/recommend','/business/order']:
  p='dynamic:create' if path.endswith('/order') else 'dynamic:run';require(p);r=c.execute('SELECT payload FROM forecast_runs WHERE id=?',(b.get('runId'),)).fetchone()
  if not r:raise rt.BusinessError('预测不存在',404)
  run=json.loads(r[0]);assert_entity(c,u,p,'clusters',run['target']['id'])
  if run.get('actorId')!=u['id'] and 'SYSTEM_ADMIN' not in u['roles']:raise rt.BusinessError('不能使用其他服务的预测结果',403)
  if b.get('associateId'):assert_entity(c,u,'workorder:create','orders',b['associateId'])
  return
 if path.startswith('/capacity'):
  require('profile:view')
  if path!='/capacity/services':assert_entity(c,u,'profile:view','services',path.rsplit('/',1)[-1])
  return
 if path.startswith('/attachments/'):
  require('workorder:view');row=c.execute('SELECT order_id FROM attachments WHERE id=?',(path.rsplit('/',1)[-1],)).fetchone()
  if not row:raise rt.BusinessError('附件不存在',404)
  assert_entity(c,u,'workorder:view','orders',row[0]);return
 if path=='/export':return
 raise rt.BusinessError('接口未授权',403)

@bp.route('/login',methods=['POST'])
def login():
 b=request.get_json(silent=True) or {};username=str(b.get('username',''));password=str(b.get('password',''))
 with rt.connection() as c:
  # Bounded per-account login attempts; identities are never inferred from localStorage.
  count=c.execute("SELECT count(*) FROM admin_events WHERE module='认证' AND action=? AND result='失败' AND time>?",('登录:'+username,(datetime.fromisoformat(rt.now())-timedelta(minutes=10)).isoformat(' '))).fetchone()[0]
  if count>=10:raise rt.BusinessError('登录失败次数过多，请10分钟后重试',429)
  r=c.execute('SELECT * FROM auth_users WHERE username=?',(username,)).fetchone()
  if not r or not check_password_hash(r['password'],password) or json.loads(r['payload'])['status']!='启用':
   event(c,'认证','登录:'+username,result='失败',reason='凭据无效',actor={'id':'ANONYMOUS','name':username[:64]});c.commit();raise rt.BusinessError('服务名、密码错误或账号已停用',401)
  u=json.loads(r['payload']);token=secrets.token_urlsafe(40);c.execute('INSERT INTO auth_sessions VALUES (?,?,?)',(hashlib.sha256(token.encode()).hexdigest(),u['id'],time.time()+3600));u['lastLoginAt']=rt.now();c.execute('UPDATE auth_users SET payload=? WHERE id=?',(rt.j(u),u['id']));event(c,'认证','登录',actor=u);c.commit();response=jsonify({'code':0,'data':public_user(c,u)})
  response.set_cookie('cloudscope_session',token,httponly=True,samesite='Lax',secure=request.is_secure,max_age=3600,path='/');return response
@bp.route('/current-user',methods=['GET'])
def me():return jsonify({'code':0,'data':require('account:view')})
@bp.route('/logout',methods=['POST'])
def logout():
 with rt.connection() as c:c.execute('DELETE FROM auth_sessions WHERE account_id=?',(g.principal['id'],));event(c,'认证','退出');c.commit()
 r=jsonify({'code':0,'data':None});r.delete_cookie('cloudscope_session');return r
@bp.route('/password',methods=['POST'])
def password():
 b=request.get_json(silent=True) or {};new=str(b.get('newPassword',''))
 if len(new)<8 or len(new)>64 or not any(x.isalpha() for x in new) or not any(x.isdigit() for x in new):raise rt.BusinessError('新密码须为8至64位，包含字母和数字')
 with rt.connection() as c:
  r=c.execute('SELECT password FROM auth_users WHERE id=?',(g.principal['id'],)).fetchone()
  if not check_password_hash(r[0],str(b.get('oldPassword',''))):raise rt.BusinessError('旧密码错误')
  c.execute('UPDATE auth_users SET password=? WHERE id=?',(generate_password_hash(new),g.principal['id']));c.execute('DELETE FROM auth_sessions WHERE account_id=?',(g.principal['id'],));event(c,'认证','修改密码');c.commit()
 return jsonify({'code':0,'data':None,'message':'密码已修改，请重新登录'})

def scoped_snapshot(c,data,u=None):
 u=u or getattr(g,'principal',None)
 if not u:return data
 out=data['pages'];clusters=rt.payloads(c,'clusters');centers=rt.payloads(c,'centers');services=rt.active_users(c)
 base=access(c,u,'data:view');risk=access(c,u,'risk:view');dynamic=access(c,u,'dynamic:view');profile=access(c,u,'profile:view');work=access(c,u,'workorder:view')
 def permitted_lines(ids):return {s['poolId'] for s in clusters if s['id'] in ids and all(x['id'] in ids for x in clusters if x['poolId']==s['poolId'])}
 base_clusters=[s for s in clusters if s['id'] in base['clusters']];base_centers={s['centerId'] for s in base_clusters}
 out['baselib']={'records':[r for r in out['baselib']['records'] if r['id'] in base['services']],'clusters':base_clusters,'pools':[l for l in out['baselib']['pools'] if l['id'] in permitted_lines(base['clusters'])],'centers':[o for o in centers if o['id'] in base_centers]}
 out['profile']['records']=[r for r in out['profile']['records'] if r['id'] in profile['services']]
 pools=permitted_lines(risk['clusters']);out['balance']['records']=[r for r in out['balance']['records'] if (r['kind']=='cluster' and r['id'] in risk['clusters']) or (r['kind']=='pool' and r['id'] in pools)];out['balance']['alarms']=[a for a in out['balance']['alarms'] if a['clusterId'] in risk['clusters']]
 d=out['dynamic'];out['dynamic']={k:d[k] for k in ['predictionConfig','meta'] if k in d};d2=out['dynamic'];d2.update({'clusters':[s for s in d['clusters'] if s['id'] in dynamic['clusters']],'services':[r for r in d['services'] if r['id'] in dynamic['services']],'pools':[l for l in d['pools'] if l['id'] in permitted_lines(dynamic['clusters'])],'riskServices':[r for r in d['riskServices'] if r['id'] in dynamic['services']],'clusterDay':{k:v for k,v in d['clusterDay'].items() if k in dynamic['clusters']}})
 w=out['workorder'];w['orders']=[o for o in w['orders'] if o['id'] in work['orders']];center_ids={s['centerId'] for s in clusters if s['id'] in work['clusters']};w['workers']=[p for p in w['workers'] if p.get('centerId') in center_ids or p['id']==u.get('workerId')]
 for p in w['workers']:
  owned=[o for o in w['orders'] if o.get('workerId')==p['id']];p['active']=sum(o['status'] not in ['已完成','已闭环'] for o in owned);p['closed']=len(owned)-p['active'];p['rate']=None;p['score']=None
 from collections import Counter
 w['statusDist']=[{'name':name,'value':count} for name,count in Counter(o['status'] for o in w['orders']).items()]
 days=w['trend']['labels'];w['trend']['series'][0]['data']=[sum(o['createdAt'][5:10]==d for o in w['orders']) for d in days];w['trend']['series'][1]['data']=[sum(o['status'] in ['已完成','已闭环'] and o['records'][-1]['time'][5:10]==d for o in w['orders']) for d in days]
 bu=out['baselib']['records'];rr=out['balance']['records'];a=out['balance']['alarms'];dash=out['dashboard'];dash['summary']={'centers':len(base_centers),'clusters':len(base_clusters),'services':len(bu),'orders':len(w['orders'])};dash['risk']=dict(Counter(a['riskLevel'] for a in a));dash['clusterTypes']=dict(Counter(s.get('clusterType','未分类') for s in base_clusters));dash['serviceTypes']=dict(Counter(r.get('serviceType','未分类') for r in bu));dash['usageCategories']=dict(Counter(r.get('usageCategory','未分类') for r in bu));dash['loadTypes']=dict(Counter(r['currentType'] for r in out['profile']['records']));dash['workorderStatuses']=w['statusDist'];dash['regions']=[{'name':r,'services':sum(x['region']==r for x in bu),'clusters':sum(s['region']==r for s in base_clusters)} for r in sorted({s['region'] for s in base_clusters})];dash['resources']={k:round(sum(r.get(key,False) for r in bu)/len(bu)*100,2) if bu else 0 for k,key in [('batchRatio','isBatch'),('autoscalingRatio','autoscalingEnabled'),('replicatedRatio','isReplicated')]};dash['trend7Days']=[{'date':day,'createdOrders':v,'completedOrders':w['trend']['series'][1]['data'][i]} for i,(day,v) in enumerate(zip(days,w['trend']['series'][0]['data']))]
 data['authorization']={'scope':u['scope'],'serviceId':u['id'],'permissions':u['permissions']};return data

@bp.route('/register',methods=['POST'])
def register():raise rt.BusinessError('账号须由授权管理员在角色权限页面绑定，暂不开放自助注册',403)

@bp.route('/profile',methods=['POST'])
def profile_update():
 require('account:view');b=request.get_json(silent=True) or {}
 with rt.connection() as c:
  row=c.execute('SELECT payload FROM auth_users WHERE id=?',(g.principal['id'],)).fetchone();u=json.loads(row[0]);before=dict(u)
  for k in ['name','phone','email']:
   if k in b:
    if not isinstance(b[k],str) or len(b[k])>120:raise rt.BusinessError('个人资料格式错误')
    u[k]=b[k].strip()
  if not u['name']:raise rt.BusinessError('姓名不能为空')
  c.execute('UPDATE auth_users SET payload=? WHERE id=?',(rt.j(u),u['id']));event(c,'个人中心','编辑资料',before,u);c.commit();return jsonify({'code':0,'data':public_user(c,u)})
