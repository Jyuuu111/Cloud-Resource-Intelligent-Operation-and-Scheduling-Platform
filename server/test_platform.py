"""Integration contract tests; every write uses an isolated runtime database."""
import copy,csv,hashlib,io,json,os,sqlite3,subprocess,sys,tempfile,unittest
from datetime import datetime,timedelta
from pathlib import Path
import server as api
from simulation import runtime as rt
ROOT=Path(__file__).resolve().parents[1]
class PlatformTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.tmp=tempfile.TemporaryDirectory();cls.base=Path(cls.tmp.name);cls.seed=cls.base/'seed'
  subprocess.run([sys.executable,str(ROOT/'server/simulation/generate.py'),'--clusters','8','--services-per-cluster','15','--days','8','--output',str(cls.seed)],check=True,capture_output=True)
  cls.saved={k:os.environ.get(k) for k in ['CLOUDSCOPE_SIMULATION_DIR','CLOUDSCOPE_RUNTIME_DB_PATH']};os.environ['CLOUDSCOPE_SIMULATION_DIR']=str(cls.seed)
  cls.digest=hashlib.sha256((cls.seed/'simulation.sqlite3').read_bytes()).hexdigest()
 @classmethod
 def tearDownClass(cls):
  assert cls.digest==hashlib.sha256((cls.seed/'simulation.sqlite3').read_bytes()).hexdigest(),'Seed was modified'
  for k,v in cls.saved.items():
   if v is None:os.environ.pop(k,None)
   else:os.environ[k]=v
  cls.tmp.cleanup()
 def setUp(self):
  os.environ['CLOUDSCOPE_RUNTIME_DB_PATH']=str(self.base/(self._testMethodName+'.sqlite3'));self.client=api.app.test_client();self.assertEqual(200,self.client.post('/api/auth/login',json={'username':'admin','password':'CloudScopeDemo!2026'}).status_code);self.data=self.get()
 def get(self):
  r=self.client.get('/api/platform/bootstrap');self.assertEqual(200,r.status_code,r.data[:400]);return r.get_json()
 def post(self,path,body,status=200):
  b={'revision':self.data['revision'],**body};r=self.client.post('/api/platform'+path,json=b);self.assertEqual(status,r.status_code,r.data[:500]);return r.get_json()
 def mutate(self,path,b):self.data=self.post(path,b);return self.data
 def cond(self):return {'kind':'cluster','objectId':'CL-001','metric':'load','model':'previous_day','start':'2025-01-18T00:00','end':'2025-01-18T23:00','horizon':4}
 def new_user(self,ident='TEST_NEW'):
  s=self.data['pages']['dynamic']['clusters'][0]
  return {'id':ident,'serviceId':ident,'serviceName':'测试服务','region':s['region'],'clusterName':s['name'],'placementMode':'单节点','originalNode':'UNKNOWN','verifiedNode':'UNKNOWN','source':'人工录入','checkStatus':'待校核','notes':'测试','history':[]}
 def predict(self):
  f={'type':'部署','serviceId':'PREDICT_NEW','serviceName':'预测新服务','clusterId':'CL-001','sourceClusterId':'CL-002','placement':'单节点','originalNode':'','proposedNode':'A','existingLoad':3,'requestedLoad':3,'equipment':'在线业务','commission':'2025-01-19T00:00','loadType':'常规服务','period':4}
  return self.post('/business/predict',{'form':f,'conditions':self.cond()})
 def test_six_pages_and_identity(self):
  pages=self.data['pages'];self.assertEqual({'dashboard','baselib','profile','balance','dynamic','workorder'},set(pages));self.assertEqual(len(pages['baselib']['records']),pages['dashboard']['summary']['services']);self.assertEqual({u['id'] for u in pages['baselib']['records']},{u['id'] for u in pages['profile']['records']});self.assertTrue(all(len(r['samples'])==96 for r in pages['balance']['records']))
 def test_users_create_edit_check_bulk_import_archive(self):
  before=len(self.data['pages']['baselib']['records']);a,b=self.new_user('TEST_A'),self.new_user('TEST_B');self.mutate('/services',{'upserts':[a,b]});self.assertEqual(before+2,len(self.data['pages']['profile']['records']));self.assertIsNone(next(r for r in self.data['pages']['profile']['records'] if r['id']=='TEST_A')['features'])
  a=next(r for r in self.data['pages']['baselib']['records'] if r['id']=='TEST_A');a.update(verifiedNode='B',checkStatus='已校核');self.mutate('/services',{'upserts':[a]});a=next(r for r in self.get()['pages']['baselib']['records'] if r['id']=='TEST_A');self.assertEqual('UNKNOWN',a['originalNode']);self.assertEqual('B',a['verifiedNode']);self.assertEqual(2,len(a['history']));self.mutate('/services',{'deletedIds':['TEST_A']});self.assertNotIn('TEST_A',[r['id'] for r in self.data['pages']['profile']['records']])
 def test_validation_and_atomic_rollback(self):
  a,b=self.new_user('TEST_A'),self.new_user('TEST_B');b['serviceId']=a['serviceId'];self.post('/services',{'upserts':[a,b]},409);self.assertEqual(self.data['revision'],self.get()['revision']);self.assertNotIn('TEST_A',[r['id'] for r in self.get()['pages']['baselib']['records']]);a.update(checkStatus='已校核');self.post('/services',{'upserts':[a]},400);a.update(placementMode='多节点副本',verifiedNode='A');self.post('/services',{'upserts':[a]},400)
 def test_version_conflict(self):
  old=self.data['revision'];self.mutate('/services',{'upserts':[self.new_user()]});self.post('/services',{'revision':old,'upserts':[self.new_user('OTHER')]},409)
 def test_profile_review_keeps_original_and_samples(self):
  row=self.data['pages']['profile']['records'][3];before=copy.deepcopy(row);typ='关键服务' if row['currentType']!='关键服务' else '常规服务';self.mutate('/profiles/review',{'id':row['id'],'type':typ,'actor':'测试校验员','notes':'运维确认'});after=next(r for r in self.get()['pages']['profile']['records'] if r['id']==row['id']);self.assertEqual(before['originalType'],after['originalType']);self.assertEqual(before['series'],after['series']);self.assertEqual(typ,after['currentType']);self.assertEqual(len(before['history'])+1,len(after['history']))
 def test_alarm_full_lifecycle_and_line(self):
  row=next(r for r in self.data['pages']['balance']['records'] if r['kind']=='cluster' and r['status']=='待确认');ident=row['id'];self.mutate('/alarms/action',{'id':ident,'action':'confirm','actor':'测试运维员'});now=datetime.fromisoformat(rt.now());d={'method':'运维治理','owner':'测试运维员','start':str(now-timedelta(minutes=10)),'end':str(now-timedelta(minutes=5)),'description':'运维处置','result':'已解决','needVisit':'是'};self.mutate('/alarms/action',{'id':ident,'action':'maintain','actor':'测试运维员','data':d});self.post('/alarms/action',{'id':ident,'action':'close','actor':'测试运维员','data':{'reason':'关闭','confirmed':True}},409);d={'target':'服务','time':str(now-timedelta(minutes=1)),'method':'电话','feedback':'运行正常','solved':'是','advice':'持续观察'};self.mutate('/alarms/action',{'id':ident,'action':'visit','actor':'测试运维员','data':d});self.mutate('/alarms/action',{'id':ident,'action':'close','actor':'测试运维员','data':{'reason':'已核实','confirmed':True}});row=next(r for r in self.get()['pages']['balance']['records'] if r['id']==ident);self.assertEqual('已关闭',row['status']);self.assertGreaterEqual(len(row['history']),4)
  line=next(r for r in self.data['pages']['balance']['records'] if r['kind']=='pool' and r['status']=='待确认');self.mutate('/alarms/action',{'id':line['id'],'action':'confirm','actor':'资源池运维员'});self.assertEqual('处理中',next(r for r in self.get()['pages']['balance']['records'] if r['id']==line['id'])['status'])
 def test_forecast_and_scope_backtest_are_causal(self):
  cond=self.cond();r=self.post('/forecast',{**cond,'object':{'id':'CL-001','kind':'cluster'}});self.assertEqual([None]*4,r['actualFuture']);self.assertEqual(24,len(r['load']['nodes']['A']['history']));self.assertEqual(4,len(r['load']['nodes']['A']['forecast']));self.assertEqual('previous_day',r['modelMetrics'][0]['key'])
  for obj in [{'kind':'all','id':'ALL'},{'kind':'campus','id':'CAMPUS-DEMO'},{'kind':'zone','id':'ZONE-0','area':'晨曦分区'},{'kind':'pool','id':self.data['pages']['dynamic']['pools'][0]['id']},{'kind':'service','id':self.data['pages']['baselib']['records'][10]['id']}]:
   result=self.post('/evaluate',{**cond,'object':obj});self.assertEqual(24,result['metrics']['samples']);self.assertEqual(24,len(result['predicted']))
  self.post('/forecast',{**cond,'end':'2025-01-19T23:00','object':{'id':'CL-001','kind':'cluster'}},400)
 def test_predict_recommend_order_and_dedup(self):
  r=self.predict();rec=self.post('/business/recommend',{'runId':r['id']});self.assertEqual(3,len(rec['candidates']));created=self.post('/business/order',{'runId':r['id']});self.data=self.get();self.assertTrue(any(o['id']==created['id'] for o in self.data['pages']['workorder']['orders']));repeat=self.post('/business/order',{'runId':r['id']});self.assertEqual(created['id'],repeat['id']);self.assertTrue(repeat['alreadyLinked']);self.assertEqual(1,sum(u['serviceId']=='PREDICT_NEW' for u in self.get()['pages']['baselib']['records']))
 def test_stale_prediction_rejected(self):
  r=self.predict();self.mutate('/services',{'upserts':[self.new_user()]});self.post('/business/recommend',{'runId':r['id']},409)
 def test_order_lifecycle_approval_updates_other_pages(self):
  r=self.predict();created=self.post('/business/order',{'runId':r['id']});self.data=self.get();ident=created['id'];worker=self.data['pages']['workorder']['workers'][0]['name'];self.mutate('/orders/action',{'id':ident,'action':'assign','payload':{'worker':worker}});self.mutate('/orders/action',{'id':ident,'action':'start'});self.post('/orders/action',{'id':ident,'action':'feedback','payload':{'feedback':{}}},400)
  form={'node':'C','artifactState':'已安装','loadType':'弹性任务','load':3.4,'controlled':'是','adjustable':'是','worker':worker,'time':rt.now(),'notes':'测试反馈','result':'实施完成','reason':'','attachments':[]};self.mutate('/orders/action',{'id':ident,'action':'save','payload':{'feedback':form}});self.assertEqual('处理中',next(o for o in self.get()['pages']['workorder']['orders'] if o['id']==ident)['status']);self.mutate('/orders/action',{'id':ident,'action':'feedback','payload':{'feedback':form}});self.mutate('/orders/action',{'id':ident,'action':'return','payload':{'reason':'补充核实'}});self.mutate('/orders/action',{'id':ident,'action':'feedback','payload':{'feedback':form}});self.mutate('/orders/action',{'id':ident,'action':'approve'});u=next(u for u in self.data['pages']['baselib']['records'] if u['serviceId']=='PREDICT_NEW');self.assertEqual('C',u['verifiedNode']);self.assertEqual('UNKNOWN',u['originalNode']);self.assertTrue(u['controlled']);profile=next(p for p in self.data['pages']['profile']['records'] if p['id']==u['id']);self.assertEqual('弹性任务',profile['currentType']);self.assertIsNone(profile['features']);self.post('/orders/action',{'id':ident,'action':'start'},409)
 def test_attachment_and_capacity_actual_samples(self):
  u=self.data['pages']['baselib']['records'][8];r=self.client.get('/api/platform/capacity/'+u['id']);self.assertEqual(200,r.status_code);d=r.get_json();self.assertEqual(24,len(d['nodes']['A']['utilization']));self.assertIsNone(d['recommendation']['currentCapacity']);order=next(o for o in self.data['pages']['workorder']['orders'] if o.get('attachments'));url=order['attachments'][0]['data'];r=self.client.get(url);self.assertEqual(200,r.status_code);r.close()
 def test_balance_export_sampling_metrics_and_line_duration(self):
  cluster=self.data['pages']['balance']['records'][0];line=next(r for r in self.data['pages']['balance']['records'] if r['kind']=='pool')
  for points in [24,48,96]:
   response=self.client.post('/api/platform/export',json={'module':'balance','ids':[cluster['id'],line['id']],'points':points})
   self.assertEqual(200,response.status_code,response.data[:300]);rows=list(csv.DictReader(io.StringIO(response.data.decode('utf-8-sig'))));self.assertEqual(2,len(rows))
   exported=next(r for r in rows if r['告警编号']==cluster['alarmId']);self.assertEqual(str(points),exported['采样点数']);self.assertEqual(cluster['first'],exported['首次发生时间']);self.assertEqual(cluster['last'],exported['最近发生时间'])
   size=96//points;rates=[]
   for start in range(0,96,size):
    nodes=[round(sum(sample['nodes'][node] for sample in cluster['samples'][start:start+size])/size,2) for node in range(3)]
    rates.append(round((max(nodes)-min(nodes))/max(nodes)*100,2))
   self.assertAlmostEqual(rates[-1],float(exported['当前负载偏斜度(%)']),places=2);self.assertAlmostEqual(max(rates),float(exported['最大负载偏斜度(%)']),places=2)
   exported_line=next(r for r in rows if r['告警编号']==line['alarmId']);self.assertEqual(sum(s['balance']>=20 for s in line['samples'])*.25,float(exported_line['异常累计时长(h)']))
  self.assertEqual(400,self.client.post('/api/platform/export',json={'module':'balance','ids':[cluster['id']],'points':12}).status_code)
  from simulation.platform_api import balance_export_row
  unknown=balance_export_row({'samples':[{'nodes':[None,None,None],'balance':None} for _ in range(96)]},24)
  self.assertIsNone(unknown['current']);self.assertIsNone(unknown['max']);self.assertIsNone(unknown['duration'])
if __name__=='__main__':unittest.main()
