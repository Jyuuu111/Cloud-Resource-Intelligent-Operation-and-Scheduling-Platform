"""End-to-end intake and administration contracts against disposable databases."""
import copy,csv,io,json,os,subprocess,sys,tempfile,unittest,uuid
from pathlib import Path
from unittest.mock import patch
import server as api
from simulation import runtime as rt
from order_intake import FIELDS

class IntakeTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.tmp=tempfile.TemporaryDirectory();cls.base=Path(cls.tmp.name);seed=cls.base/'seed'
  subprocess.run([sys.executable,str(Path(__file__).parent/'simulation/generate.py'),'--clusters','8','--services-per-cluster','15','--days','8','--output',str(seed)],check=True,capture_output=True)
  cls.saved={k:os.environ.get(k) for k in ['CLOUDSCOPE_SIMULATION_DIR','CLOUDSCOPE_RUNTIME_DB_PATH']};os.environ['CLOUDSCOPE_SIMULATION_DIR']=str(seed)
 @classmethod
 def tearDownClass(cls):
  for k,v in cls.saved.items():
   if v is None:os.environ.pop(k,None)
   else:os.environ[k]=v
  cls.tmp.cleanup()
 def setUp(self):
  os.environ['CLOUDSCOPE_RUNTIME_DB_PATH']=str(self.base/(self._testMethodName+'.sqlite3'));self.client=self.login('admin');self.data=self.get('/api/platform/bootstrap')
 def login(self,name):
  client=api.app.test_client();r=client.post('/api/auth/login',json={'username':name,'password':'CloudScopeDemo!2026' if name=='admin' else 'CloudScopeDemo!2026'});self.assertEqual(200,r.status_code,r.data[:400]);return client
 def get(self,path,client=None,status=200):
  r=(client or self.client).get(path);self.assertEqual(status,r.status_code,r.data[:400]);return r.get_json()
 def post(self,path,body,client=None,status=200):
  r=(client or self.client).post(path,json=body);self.assertEqual(status,r.status_code,r.data[:600]);return r.get_json()
 def record(self,**extra):
  u=self.data['pages']['baselib']['records'][0];return dict(businessType='故障检修',clusterId=u['clusterId'],serviceId=u['serviceId'],externalId='EXT-'+uuid.uuid4().hex,notes='工单集成验证',**extra)
 def create(self,record=None,request_id=None,client=None,status=200):
  client=client or self.client;rev=self.get('/api/platform/bootstrap',client)['revision'];return self.post('/api/platform/orders/create',{'revision':rev,'requestId':request_id or uuid.uuid4().hex,'record':record or self.record()},client,status)
 def upload(self,records=None,data=None,filename='orders.csv',client=None):
  if data is None:
   stream=io.StringIO();w=csv.writer(stream);w.writerow([label for _,label in FIELDS]);w.writerows([[r.get(k,'') for k,_ in FIELDS] for r in records]);data=stream.getvalue().encode('utf-8-sig')
  return (client or self.client).post('/api/platform/orders/import/preview',data={'file':(io.BytesIO(data),filename)},content_type='multipart/form-data')
 def counts(self):
  with rt.connection() as c:return tuple(c.execute('SELECT COUNT(*) FROM '+table).fetchone()[0] for table in ['work_orders','services','service_samples'])
 def test_manual_idempotency_and_refresh(self):
  record=self.record();key=uuid.uuid4().hex;before=self.counts();result=self.create(record,key);ident=result['intake']['ids'][0];self.assertEqual(before[0]+1,self.counts()[0]);self.assertEqual('待派单',next(o for o in result['pages']['workorder']['orders'] if o['id']==ident)['status'])
  again=self.post('/api/platform/orders/create',{'revision':0,'requestId':key,'record':record});self.assertTrue(again['intake']['cached']);self.assertEqual(result['intake']['ids'],again['intake']['ids']);self.assertEqual(before[0]+1,self.counts()[0]);self.create(record,status=400)
  self.post('/api/platform/orders/create',{'revision':again['revision'],'requestId':key,'record':{**record,'notes':'变化'}},status=409)
  audit=self.get('/api/admin/modules/audit')['rows'];self.assertTrue(any(e['action']=='手工录入工单' and e.get('after',{}).get('id')==ident for e in audit))
 def test_new_installation_full_workflow_and_database(self):
  record={**self.record(),'businessType':'部署','serviceId':'INTAKE_NEW','serviceName':'工单部署测试','placement':'单节点','estimatedLoad':4};before=self.counts();result=self.create(record);ident=result['intake']['ids'][0];self.assertEqual((before[0]+1,before[1]+1,before[2]),self.counts())
  worker=result['pages']['workorder']['workers'][0]['name']
  feedback={'node':'B','artifactState':'已安装','loadType':'弹性任务','load':3.6,'controlled':'是','adjustable':'是','worker':worker,'time':rt.now(),'result':'实施完成','notes':'验收验证','attachments':[]}
  for action,payload in [('assign',{'worker':worker}),('start',{}),('feedback',{'feedback':feedback}),('approve',{})]:
   result=self.post('/api/platform/orders/action',{'id':ident,'action':action,'payload':payload,'revision':self.get('/api/platform/bootstrap')['revision']})
  self.assertEqual('已完成',next(o for o in result['pages']['workorder']['orders'] if o['id']==ident)['status']);user=next(u for u in result['pages']['baselib']['records'] if u['serviceId']=='INTAKE_NEW');self.assertEqual('B',user['verifiedNode']);self.assertTrue(user['controlled']);profile=next(p for p in result['pages']['profile']['records'] if p['id']==user['id']);self.assertEqual('弹性任务',profile['currentType']);self.assertIsNone(profile['features'])
 def test_csv_preview_atomic_import_and_duplicate_file(self):
  records=[self.record(),self.record()];before=self.counts();response=self.upload(records);self.assertEqual(200,response.status_code,response.data[:500]);preview=response.get_json();self.assertEqual(0,preview['invalid']);self.assertEqual(before,self.counts())
  result=self.post('/api/platform/orders/import/commit',{'token':preview['token'],'revision':self.data['revision'],'records':[]});self.assertEqual(2,result['intake']['count']);self.assertEqual(before[0]+2,self.counts()[0]);again=self.post('/api/platform/orders/import/commit',{'token':preview['token'],'revision':0});self.assertTrue(again['intake']['cached']);self.assertEqual(2,self.upload(records).get_json()['invalid'])
 def test_bad_row_rolls_back_entire_upload(self):
  good={**self.record(),'businessType':'部署','serviceId':'ROLLBACK_NEW','serviceName':'回滚验证','placement':'单节点','estimatedLoad':3};bad={**self.record(),'serviceId':'DOES_NOT_EXIST'};before=self.counts();p=self.upload([good,bad]).get_json();self.assertEqual(1,p['invalid']);self.post('/api/platform/orders/import/commit',{'token':p['token'],'revision':self.data['revision']},status=400);self.assertEqual(before,self.counts())
  repeated=self.record();self.assertEqual(1,self.upload([repeated,repeated]).get_json()['invalid'])
 def test_templates_xlsx_formulas_and_limits(self):
  from openpyxl import load_workbook
  r=self.client.get('/api/platform/orders/template');self.assertEqual(200,r.status_code);data=r.data;r.close();p=self.upload(data=data,filename='template.xlsx');self.assertEqual(200,p.status_code,p.data[:500]);self.assertEqual(0,p.get_json()['invalid'])
  book=load_workbook(io.BytesIO(data));book.active['J2']='=1+1';stream=io.BytesIO();book.save(stream);book.close();self.assertEqual(400,self.upload(data=stream.getvalue(),filename='formula.xlsx').status_code)
  self.assertEqual(400,self.upload(data=b'x'*(4*1024*1024+1)).status_code);self.assertEqual(400,self.upload(data=b'pdf',filename='file.pdf').status_code);self.assertEqual(400,self.upload([self.record() for _ in range(501)]).status_code)
  r=self.client.get('/api/platform/orders/template?format=csv');self.assertEqual(200,r.status_code);self.assertTrue(r.data.startswith(b'\xef\xbb\xbf'));r.close()
 def test_permissions_foreign_cluster_and_preview_owner(self):
  analyst=self.login('handler');self.get('/api/platform/orders/catalog',analyst,403);self.create(client=analyst,status=403);self.assertEqual(403,self.upload([self.record()],client=analyst).status_code)
  region=self.login('analyst');foreign=next(u for u in self.data['pages']['baselib']['records'] if u['region']!='晨曦分区');self.create({**self.record(),'serviceId':foreign['serviceId'],'clusterId':foreign['clusterId']},client=region,status=400)
  p=self.upload([self.record()]).get_json();self.post('/api/platform/orders/import/commit',{'token':p['token'],'revision':self.data['revision']},region,404)
  self.assertEqual(401,api.app.test_client().get('/api/platform/orders/catalog').status_code)
 def test_stale_preview_and_concurrent_revision(self):
  p=self.upload([self.record()]).get_json();self.create();self.post('/api/platform/orders/import/commit',{'token':p['token'],'revision':self.data['revision']},status=409)
  with rt.connection() as c:c.execute("UPDATE order_import_previews SET expires_at='2000-01-01 00:00:00'");c.commit()
  self.post('/api/platform/orders/import/commit',{'token':p['token'],'revision':self.get('/api/platform/bootstrap')['revision']},status=409)
 def test_migration_approval_syncs_user_and_profile(self):
  u=self.data['pages']['baselib']['records'][0];target=next(s for s in self.data['pages']['dynamic']['clusters'] if s['id']!=u['clusterId']);r=self.create({**self.record(),'businessType':'迁移','clusterId':target['id']});ident=r['intake']['ids'][0];worker=r['pages']['workorder']['workers'][0]['name'];f={'node':'A' if u['placementMode']=='单节点' else 'ABC','artifactState':'已安装','loadType':'常规服务','load':3,'controlled':'否','adjustable':'否','worker':worker,'time':rt.now(),'result':'实施完成','attachments':[]}
  for action,p in [('assign',{'worker':worker}),('start',{}),('feedback',{'feedback':f}),('approve',{})]:r=self.post('/api/platform/orders/action',{'id':ident,'action':action,'payload':p,'revision':r['revision']})
  changed=next(x for x in r['pages']['baselib']['records'] if x['id']==u['id']);self.assertEqual(target['id'],changed['clusterId']);self.assertEqual(target['name'],changed['clusterName']);self.assertEqual(target['id'],next(x for x in r['pages']['profile']['records'] if x['id']==u['id'])['clusterId'])
 def test_admin_quality_monitor_and_business_refresh(self):
  with patch('ai.provider.generate',side_effect=AssertionError('监控不可请求付费模型')):
   dashboard=self.get('/api/admin/dashboard')['data'];self.assertIn('aiService',dashboard);self.assertEqual(self.data['meta']['asOf'],dashboard['dataAsOf']);monitor=self.post('/api/admin/monitor/retry',{});self.assertTrue(any(r['服务']=='千问决策助手' for r in monitor['rows']))
  source=self.get('/api/admin/modules/dataSources')['rows'][0];r=self.post('/api/admin/modules/dataSources/action',{'id':source['id'],'version':source['version'],'action':'测试连接','confirmed':True,'reason':'数据库联调测试'})['row'];self.assertEqual(len(self.data['pages']['baselib']['records']),r['quality']['serviceCount']);self.assertGreater(r['quality']['sampleCount'],0);self.assertEqual(15,r['quality']['intervalMinutes']);self.assertIn('本地连接可用',self.get('/api/admin/dashboard')['data']['statusCards'][2]['value'])
  old_rev=self.get('/api/admin/dashboard')['data']['currentConfig']['version'];self.create();new=self.get('/api/admin/dashboard')['data'];self.assertNotEqual(old_rev,new['currentConfig']['version']);self.assertTrue(any('手工录入工单' in r['title'] for r in new['recentOperations']))

if __name__=='__main__':unittest.main()
