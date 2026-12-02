"""Authorization and admin integration tests, isolated from normal runtime data."""
import copy,json,os,subprocess,sys,tempfile,unittest
from pathlib import Path
import server as api
ROOT=Path(__file__).resolve().parents[1]
class AdminAuthorizationTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.tmp=tempfile.TemporaryDirectory();cls.base=Path(cls.tmp.name);cls.seed=cls.base/'seed';subprocess.run([sys.executable,str(ROOT/'server/simulation/generate.py'),'--clusters','8','--services-per-cluster','15','--days','8','--output',str(cls.seed)],check=True,capture_output=True);cls.saved={k:os.environ.get(k) for k in ['CLOUDSCOPE_SIMULATION_DIR','CLOUDSCOPE_RUNTIME_DB_PATH']};os.environ['CLOUDSCOPE_SIMULATION_DIR']=str(cls.seed)
 @classmethod
 def tearDownClass(cls):
  for k,v in cls.saved.items():
   if v is None:os.environ.pop(k,None)
   else:os.environ[k]=v
  cls.tmp.cleanup()
 def setUp(self):
  os.environ['CLOUDSCOPE_RUNTIME_DB_PATH']=str(self.base/(self._testMethodName+'.sqlite3'));self.admin=self.client('admin');self.full=self.get(self.admin,'/api/platform/bootstrap')
 def client(self,name):
  c=api.app.test_client();r=c.post('/api/auth/login',json={'username':name,'password':'CloudScopeDemo!2026' if name=='admin' else 'CloudScopeDemo!2026'});self.assertEqual(200,r.status_code,r.data[:300]);return c
 def get(self,c,path,status=200):
  r=c.get(path);self.assertEqual(status,r.status_code,r.data[:500]);return r.get_json()
 def post(self,c,path,b,status=200):
  r=c.post(path,json=b);self.assertEqual(status,r.status_code,r.data[:500]);return r.get_json() if 'json' in r.content_type else r.data
 def revision(self,c):return self.get(c,'/api/platform/bootstrap')['revision']
 def confirmed(self,**cpuargs):return {'confirmed':True,'reason':'集成测试操作说明',**cpuargs}
 def test_anonymous_and_forged_identity_denied(self):
  c=api.app.test_client()
  for path in ['/api/platform/bootstrap','/api/admin/modules/roles','/api/admin/dashboard','/api/simulation/v2/manifest']:self.get(c,path,401)
  self.post(c,'/api/auth/login',{'username':'admin','password':'wrong'},401);self.assertEqual(401,c.get('/api/platform/bootstrap',headers={'Authorization':'Bearer forged-admin'}).status_code)
 def test_regional_snapshot_isolation_and_legacy_bypass(self):
  c=self.client('analyst');data=self.get(c,'/api/platform/bootstrap');p=data['pages'];self.assertEqual(30,len(p['baselib']['records']));self.assertEqual(2,len(p['dynamic']['clusters']));self.assertEqual(30,len(p['profile']['records']));self.assertTrue(all(u['region']=='晨曦分区' for u in p['baselib']['records']));self.assertTrue(all(o['clusterId'] in {s['id'] for s in p['dynamic']['clusters']} for o in p['workorder']['orders']));self.assertEqual(2,p['dashboard']['summary']['clusters']);self.assertEqual(30,p['dashboard']['summary']['services']);self.get(c,'/api/admin/dashboard',403);self.get(c,'/api/simulation/v2/snapshots/baselib',403);self.get(c,'/api/area-user-data',403)
 def test_region_mutation_target_and_export(self):
  c=self.client('zone_admin');own=self.get(c,'/api/platform/bootstrap');local=copy.deepcopy(own['pages']['baselib']['records'][0]);foreign=next(r for r in self.full['pages']['baselib']['records'] if r['region']!='晨曦分区');local['notes']='授权区域修改';r=self.post(c,'/api/platform/services',{'revision':own['revision'],'upserts':[local]});self.assertEqual('授权区域修改',next(x for x in r['pages']['baselib']['records'] if x['id']==local['id'])['notes']);self.post(c,'/api/platform/services',{'revision':r['revision'],'upserts':[foreign]},403);local['clusterName']=foreign['clusterName'];self.post(c,'/api/platform/services',{'revision':r['revision'],'upserts':[local]},403);self.post(c,'/api/platform/export',{'module':'baselib','ids':[foreign['id']]},403);csv=self.post(c,'/api/platform/export',{'module':'baselib','ids':[r['pages']['baselib']['records'][0]['id']]});self.assertTrue(csv.startswith(b'\xef\xbb\xbf'));self.assertNotIn(foreign['serviceId'].encode(),csv)
 def test_read_only_analyst_cannot_modify_or_admin(self):
  c=self.client('analyst');row=self.get(c,'/api/platform/bootstrap')['pages']['baselib']['records'][0];self.post(c,'/api/platform/services',{'revision':self.revision(c),'upserts':[row]},403);self.post(c,'/api/admin/services/bind',self.confirmed(id='AUTH-analyst',roles=['SYSTEM_ADMIN'],scope={'type':'ALL'}),403)
 def test_balance_export_retains_region_and_line_scope(self):
  c=self.client('analyst');own=self.get(c,'/api/platform/bootstrap')['pages']['balance']['records'];allowed={r['id'] for r in own}
  local=next(r for r in own if r['kind']=='cluster');data=self.post(c,'/api/platform/export',{'module':'balance','ids':[local['id']],'points':96});self.assertIn('当前负载偏斜度(%)'.encode(),data)
  for kind in ['cluster','pool']:
   foreign=next((r for r in self.full['pages']['balance']['records'] if r['kind']==kind and r['id'] not in allowed),None)
   self.assertIsNotNone(foreign);self.post(c,'/api/platform/export',{'module':'balance','ids':[local['id'],foreign['id']],'points':96},403)
 def test_predict_object_and_scope_enforced(self):
  c=self.client('analyst');foreign=next(s for s in self.full['pages']['dynamic']['clusters'] if s['region']!='晨曦分区');cond={'metric':'load','model':'previous_day','start':'2025-01-18T00:00','end':'2025-01-18T23:00','horizon':4};self.post(c,'/api/platform/forecast',{**cond,'object':{'kind':'cluster','id':foreign['id']}},403);result=self.post(c,'/api/platform/evaluate',{**cond,'object':{'kind':'all','id':'ALL'}});self.assertEqual(2,result['memberCount'])
 def test_self_scope_only_assigned_workorders(self):
  c=self.client('handler');u=self.get(c,'/api/auth/current-user')['data'];data=self.get(c,'/api/platform/bootstrap');orders=data['pages']['workorder']['orders'];self.assertTrue(orders);self.assertTrue(all(o.get('workerId')==u['workerId'] for o in orders));foreign=next(o for o in self.full['pages']['workorder']['orders'] if o.get('workerId')!=u['workerId']);self.post(c,'/api/platform/orders/action',{'id':foreign['id'],'action':'save','revision':data['revision'],'payload':{'feedback':{}}},403);self.assertFalse(data['pages']['baselib']['records']);self.post(c,'/api/platform/export',{'module':'workorder','ids':[foreign['id']]},403)
 def test_binding_cluster_scope_immediate_and_revoke(self):
  c=self.client('analyst');panel=self.get(self.admin,'/api/admin/modules/roles');u=next(x for x in panel['services'] if x['username']=='analyst');cluster=next(s for s in panel['clusters'] if s['region']=='晨曦分区');self.post(self.admin,'/api/admin/services/bind',self.confirmed(id=u['id'],version=u['version'],roles=u['roles'],scope={'type':'CLUSTERS','clusterIds':[cluster['id']],'regionIds':[]}));data=self.get(c,'/api/platform/bootstrap');self.assertEqual(15,len(data['pages']['baselib']['records']));self.assertEqual(1,len(data['pages']['dynamic']['clusters']));u=next(x for x in self.get(self.admin,'/api/admin/modules/roles')['services'] if x['username']=='analyst');self.post(self.admin,'/api/admin/services/bind',self.confirmed(id=u['id'],version=u['version'],roles=u['roles'],scope=u['scope'],status='停用'));self.get(c,'/api/platform/bootstrap',401)
 def test_roles_matrix_changes_and_last_admin_guard(self):
  p=self.get(self.admin,'/api/admin/modules/roles');r=copy.deepcopy(next(x for x in p['roles'] if x['code']=='BUSINESS_ANALYST'));r['permissions']=[v for v in r['permissions'] if v!='data:export'];self.post(self.admin,'/api/admin/roles/save',self.confirmed(role=r,version=r['version']));analyst=self.client('analyst');row=self.get(analyst,'/api/platform/bootstrap')['pages']['baselib']['records'][0];self.post(analyst,'/api/platform/export',{'module':'baselib','ids':[row['id']]},403);u=next(x for x in p['services'] if x['username']=='admin');self.post(self.admin,'/api/admin/services/bind',self.confirmed(id=u['id'],version=u['version'],roles=['BUSINESS_ANALYST'],scope={'type':'ALL'}),400);self.post(self.admin,'/api/admin/roles/delete',self.confirmed(code='SYSTEM_ADMIN'),400)
 def test_model_validation_activation_evaluation_link(self):
  r=self.get(self.admin,'/api/admin/models')['models'][1];bad=copy.deepcopy(r['params']);bad['confidenceThreshold']=2;self.post(self.admin,'/api/admin/models/save',self.confirmed(code=r['code'],version=r['version'],params=bad,adapter=r['adapter']),400);self.post(self.admin,'/api/admin/models/save',{'code':r['code'],'version':r['version'],'params':r['params']},400);r['params']['predLen']=8;new=self.post(self.admin,'/api/admin/models/save',self.confirmed(code=r['code'],version=r['version'],params=r['params'],adapter='previous_week',activate=True));cfg=self.get(self.admin,'/api/platform/bootstrap')['pages']['dynamic']['predictionConfig'];self.assertEqual('WeeklyBaseline',cfg['code']);self.assertEqual(8,cfg['params']['predLen']);result=self.post(self.admin,'/api/admin/models/evaluate',{'code':'WeeklyBaseline'});self.assertEqual(24,len(result['evaluation']['actual']));self.assertIn('previous_week',result['model']);self.assertEqual(new['version'],result['modelVersion'])
 def test_risk_rules_validation_version_and_business_link(self):
  row={'规则名称':'测试区域高风险规则','下限(%)':0,'上限(%)':100.001,'持续时长(h)':.25,'统计方式':'连续','风险等级':'高风险','处置方式':'观察','适用区域':'晨曦分区','说明':'测试'};rule=self.post(self.admin,'/api/admin/modules/riskRules/save',self.confirmed(row=row));self.post(self.admin,'/api/admin/modules/riskRules/action',self.confirmed(id=rule['id'],version=rule['version'],action='启用'));data=self.get(self.admin,'/api/platform/bootstrap');self.assertTrue(all(r['risk']=='严重' for r in data['pages']['balance']['records'] if r['kind']=='cluster' and r['region']=='晨曦分区'));self.assertTrue(all(r['riskLevel']=='高风险' for r in data['pages']['dynamic']['riskServices'] if r['region']=='晨曦分区'));rule=next(r for r in self.get(self.admin,'/api/admin/modules/riskRules')['rows'] if r['id']==rule['id']);self.post(self.admin,'/api/admin/modules/riskRules/action',self.confirmed(id=rule['id'],version=rule['version'],action='删除'));row['下限(%)']=101;self.post(self.admin,'/api/admin/modules/riskRules/save',self.confirmed(row=row),400)
 def test_source_test_sync_logs_and_missing_external(self):
  r=self.get(self.admin,'/api/admin/modules/dataSources')['rows'][0]
  for action in ['测试连接','立即同步']:
   r=self.post(self.admin,'/api/admin/modules/dataSources/action',self.confirmed(id=r['id'],version=r['version'],action=action))['row']
  self.assertIn('模拟同步完成',r['logs'][-1]['status']);self.assertIn('未连接外部采集系统',r['logs'][-1]['message']);row={k:r[k] for k in ['数据源','类型','同步周期','适用区域','说明']};row['类型']='外部接口（未接入）';r=self.post(self.admin,'/api/admin/modules/dataSources/save',self.confirmed(id=r['id'],version=r['version'],row=row));self.post(self.admin,'/api/admin/modules/dataSources/action',self.confirmed(id=r['id'],version=r['version'],action='测试连接'),422)
 def test_order_policy_fields_persist_and_monitor(self):
  r=self.get(self.admin,'/api/admin/modules/workorderRules')['rows'][0];row={k:r[k] for k in ['规则名称','风险等级','工单类型','自动创建','处理时限','责任角色','适用区域','审批要求','运维反馈要求','超时提醒','触发条件','说明']};row.update(处理时限=48,审批要求='是');r=self.post(self.admin,'/api/admin/modules/workorderRules/save',self.confirmed(id=r['id'],version=r['version'],row=row));self.assertEqual(48,r['处理时限']);m=self.post(self.admin,'/api/admin/monitor/retry',{});self.assertTrue(all(x['最近检查时间'] for x in m['rows']));self.assertEqual('未接入',next(x for x in m['rows'] if x['服务']=='外部模型服务')['状态'])
 def test_audit_failure_diff_filters_and_export(self):
  self.post(self.admin,'/api/admin/roles/delete',self.confirmed(code='SYSTEM_ADMIN'),400);r=self.get(self.admin,'/api/admin/modules/audit');self.assertTrue(any(e['result']=='失败' and e['reason'] for e in r['rows']));self.post(self.admin,'/api/auth/profile',{'name':'审计测试管理员'});r=self.get(self.admin,'/api/admin/modules/audit');self.assertTrue(any(e.get('before') and e.get('after') for e in r['rows']));blob=self.post(self.admin,'/api/admin/audit/export',{'module':'个人中心'});self.assertTrue(blob.startswith(b'\xef\xbb\xbf'));self.assertNotIn(b'pbkdf2',blob)
 def test_local_frontend_origins_and_explicit_override(self):
  import socket
  from unittest.mock import patch
  for host in ['localhost','127.0.0.1',*socket.gethostbyname_ex(socket.gethostname())[2]]:
   for port in [8082]:
    r=self.admin.post('/api/auth/login',json={'username':'admin','password':'CloudScopeDemo!2026'},headers={'Origin':'http://%s:%s'%(host,port)})
    self.assertEqual(200,r.status_code,r.data)
  for origin in ['https://untrusted.example','http://localhost:9999','http://localhost.evil.example:8080','null']:
   self.assertEqual(403,self.admin.post('/api/auth/login',json={},headers={'Origin':origin}).status_code)
  with patch.dict('os.environ',{'CLOUDSCOPE_ALLOWED_ORIGINS':' https://cloudscope.example/ '}):
   self.assertEqual(403,self.admin.post('/api/auth/login',json={},headers={'Origin':'http://localhost:8081'}).status_code)
   self.assertEqual(200,self.admin.post('/api/auth/login',json={'username':'admin','password':'CloudScopeDemo!2026'},headers={'Origin':'https://cloudscope.example'}).status_code)
 def test_session_password_and_cross_origin(self):
  c=self.client('analyst');self.post(c,'/api/auth/password',{'oldPassword':'wrong','newPassword':'Changed@2026'},400);self.post(c,'/api/auth/password',{'oldPassword':'CloudScopeDemo!2026','newPassword':'Changed@2026'});self.get(c,'/api/auth/current-user',401);self.assertEqual(403,self.admin.post('/api/admin/monitor/retry',json={},headers={'Origin':'https://untrusted.example'}).status_code)
 def test_order_deadline_and_no_approval_policy_effect(self):
  rule=self.get(self.admin,'/api/admin/modules/workorderRules')['rows'][0];row={k:rule[k] for k in ['规则名称','风险等级','工单类型','自动创建','处理时限','责任角色','适用区域','审批要求','运维反馈要求','超时提醒','触发条件','说明']};row.update(工单类型='部署',处理时限=48,审批要求='否');self.post(self.admin,'/api/admin/modules/workorderRules/save',self.confirmed(id=rule['id'],version=rule['version'],row=row))
  form={'type':'部署','serviceId':'POLICY-NEW','serviceName':'策略测试服务','clusterId':'CL-001','sourceClusterId':'CL-002','placement':'单节点','originalNode':'','proposedNode':'A','existingLoad':3,'requestedLoad':3,'equipment':'在线业务','commission':'2025-01-19T00:00','loadType':'常规服务','period':4};cond={'kind':'cluster','objectId':'CL-001','metric':'load','model':'previous_day','start':'2025-01-18T00:00','end':'2025-01-18T23:00','horizon':4}
  run=self.post(self.admin,'/api/platform/business/predict',{'form':form,'conditions':cond,'revision':self.revision(self.admin)});created=self.post(self.admin,'/api/platform/business/order',{'runId':run['id'],'revision':self.revision(self.admin)});data=self.get(self.admin,'/api/platform/bootstrap');order=next(o for o in data['pages']['workorder']['orders'] if o['id']==created['id']);self.assertEqual(rule['id'],order['policyId']);self.assertFalse(order['policy']['requireApproval'])
  from datetime import datetime
  self.assertEqual(48,(datetime.fromisoformat(order['deadline'])-datetime.fromisoformat(order['createdAt'])).total_seconds()/3600)
  worker=data['pages']['workorder']['workers'][0]['name']
  for action,payload in [('assign',{'worker':worker}),('start',{}),('feedback',{'feedback':{'node':'B','artifactState':'已安装','loadType':'常规服务','load':3,'controlled':'否','adjustable':'否','worker':worker,'time':__import__('simulation.runtime',fromlist=['now']).now(),'result':'正常','notes':'策略自动完成','attachments':[]}})]:self.post(self.admin,'/api/platform/orders/action',{'id':order['id'],'revision':self.revision(self.admin),'action':action,'payload':payload})
  self.assertEqual('已完成',next(o for o in self.get(self.admin,'/api/platform/bootstrap')['pages']['workorder']['orders'] if o['id']==order['id'])['status'])
 def test_confirm_alarm_triggers_policy_once(self):
  rule=self.get(self.admin,'/api/admin/modules/workorderRules')['rows'][0];alarm=next(r for r in self.full['pages']['balance']['records'] if r['kind']=='cluster' and r['status']=='待确认');level={'轻度':'低风险','中度':'中风险','严重':'高风险'}[alarm['risk']];row={k:rule[k] for k in ['规则名称','风险等级','工单类型','自动创建','处理时限','责任角色','适用区域','审批要求','运维反馈要求','超时提醒','触发条件','说明']};row.update(风险等级=level,自动创建='是',触发条件=level+'告警确认')
  self.post(self.admin,'/api/admin/modules/workorderRules/save',self.confirmed(id=rule['id'],version=rule['version'],row=row))
  from simulation import runtime
  with runtime.connection() as c:
   for record in c.execute('SELECT id,payload FROM work_orders WHERE alarm_id=?',(alarm['alarmId'],)).fetchall():
    payload=json.loads(record['payload']);payload['status']='已完成';c.execute('UPDATE work_orders SET status=?,payload=? WHERE id=?',('已完成',runtime.j(payload),record['id']))
   c.commit()
  self.post(self.admin,'/api/platform/alarms/action',{'id':alarm['id'],'action':'confirm','actor':'测试','revision':self.revision(self.admin)})
  orders=self.get(self.admin,'/api/platform/bootstrap')['pages']['workorder']['orders'];self.assertEqual(1,len([o for o in orders if o.get('source')=='policy-simulation' and o.get('alarmId')==alarm['alarmId']]))
if __name__=='__main__':unittest.main()
