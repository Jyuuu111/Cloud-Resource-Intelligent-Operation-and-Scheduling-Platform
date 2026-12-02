"""Real database contracts for the UI's modular reads and minimal mutations."""
import json,os,subprocess,sys,tempfile,unittest,uuid
from pathlib import Path
from unittest.mock import patch
import server as api
from simulation import runtime as rt

class ViewMigrationTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.tmp=tempfile.TemporaryDirectory();cls.base=Path(cls.tmp.name);cls.seed=cls.base/'seed'
  subprocess.run([sys.executable,str(Path(__file__).parent/'simulation/generate.py'),'--clusters','8','--services-per-cluster','15','--days','8','--output',str(cls.seed)],check=True,capture_output=True)
  cls.saved={k:os.environ.get(k) for k in ['CLOUDSCOPE_SIMULATION_DIR','CLOUDSCOPE_RUNTIME_DB_PATH']};os.environ['CLOUDSCOPE_SIMULATION_DIR']=str(cls.seed)
 @classmethod
 def tearDownClass(cls):
  for k,v in cls.saved.items():
   if v is None:os.environ.pop(k,None)
   else:os.environ[k]=v
  cls.tmp.cleanup()
 def setUp(self):
  os.environ['CLOUDSCOPE_RUNTIME_DB_PATH']=str(self.base/(self._testMethodName+'.sqlite3'));self.client=self.login('admin')
 def login(self,name):
  client=api.app.test_client();self.assertEqual(200,client.post('/api/auth/login',json={'username':name,'password':'CloudScopeDemo!2026'}).status_code);return client
 def get(self,name,filters=None,page=1,limit=10,client=None,after=None):
  query={'filters':json.dumps(filters or {}),'page':page,'limit':limit}
  if after is not None:query['after']=after
  result=(client or self.client).get('/api/platform/v2/views/'+name,query_string=query);self.assertEqual(200,result.status_code,result.data[:800]);return result.get_json()
 def test_all_modules_without_compatibility_snapshots(self):
  with patch.object(rt,'snapshots',side_effect=AssertionError('No full snapshot')),patch.object(rt,'daily_features',side_effect=AssertionError('No history scan per GET')):
   for name in ['dashboard','baselib','profile','balance','dynamic','workorder']:
    data=self.get(name);self.assertEqual(name,data['view']);self.assertIn(name,data['pages'])
    if name!='dashboard':self.assertEqual([name],list(data['pages']))
    p=data['pages'][name]
    if 'paging' in p:self.assertLessEqual(len(p.get('records',p.get('orders',p.get('riskServices',[])))),10)
 def test_server_pagination_scoped_totals_and_filters(self):
  first=self.get('baselib');p=first['pages']['baselib'];self.assertEqual(120,p['paging']['total']);self.assertEqual(120,p['stats']['total'])
  second=self.get('baselib',page=2,after=p['paging']['nextCursor'])['pages']['baselib'];self.assertTrue(set(r['id'] for r in p['records']).isdisjoint(r['id'] for r in second['records']))
  analyst=self.login('analyst');p=self.get('baselib',client=analyst)['pages']['baselib'];self.assertEqual(30,p['paging']['total']);self.assertEqual(30,p['stats']['total']);self.assertTrue(all(r['region']=='晨曦分区' for r in p['records']))
  row=p['records'][0];p=self.get('baselib',{'serviceId':row['serviceId']},client=analyst)['pages']['baselib'];self.assertEqual(1,p['paging']['total'])
  risk=self.get('balance',client=analyst)['pages']['balance'];clusters=[r['id'] for r in risk['records'] if r['kind']=='cluster'];self.assertEqual(30,sum(risk['serviceCounts'][ident] for ident in clusters))
 def test_resource_hierarchy_across_schema_filters_and_capacity(self):
  data=self.get('dynamic',{'domain':'演示域','campus':'星云资源园区','zone':'晨曦分区'})
  self.assertEqual('3.0',data['meta']['schemaVersion'])
  page=data['pages']['dynamic'];self.assertEqual(30,page['paging']['total'])
  self.assertTrue(all(r['domain']=='演示域' and r['campus']=='星云资源园区' and r['zone']=='晨曦分区' for r in page['riskServices']))
  self.assertEqual(0,self.get('dynamic',{'campus':'不存在的模拟园区'})['pages']['dynamic']['paging']['total'])
  service=page['riskServices'][0];response=self.client.get('/api/platform/capacity/'+service['id'])
  self.assertEqual(200,response.status_code);detail=response.get_json()
  for field in ['serviceId','serviceName','assetId','clusterName','poolName','domain','campus','zone']:
   self.assertEqual(service[field],detail[field])
  with rt.connection() as c:
   self.assertIn('zone',[r['name'] for r in c.execute('PRAGMA table_info(centers)')])
 def test_dashboard_matches_authorized_business_counts(self):
  old=self.client.get('/api/platform/bootstrap').get_json()['pages'];new=self.get('dashboard')['pages']
  self.assertEqual(old['dashboard']['summary'],new['dashboard']['summary']);self.assertEqual(old['dashboard']['resources'],new['dashboard']['resources'])
  self.assertEqual(old['dashboard']['workorderStatuses'],sorted(new['dashboard']['workorderStatuses'],key=lambda x:next(i for i,r in enumerate(old['dashboard']['workorderStatuses']) if r['name']==x['name'])))
  self.assertEqual({r['id']:r['risk'] for r in old['balance']['records']},{r['id']:r['risk'] for r in new['balance']['records']})
 def test_profile_aggregate_values_cover_all_pages(self):
  p=self.get('profile',limit=7)['pages']['profile'];self.assertEqual(120,p['total']);self.assertEqual(7,len(p['records']));self.assertEqual(120,sum(r['value'] for r in p['charts']['distribution']))
  with rt.connection() as c:
   expected=c.execute("SELECT SUM(json_extract(payload,'$.series24[0]')) FROM service_profiles").fetchone()[0]
  self.assertAlmostEqual(round(expected,3),p['charts']['peak']['data'][0]);self.assertLessEqual(len(p['charts']['stability']['months']),31)
  member=self.get('profile',{'group':'protect'})['pages']['profile'];self.assertTrue(all(r['currentType']=='关键服务' for r in member['records']))
  self.assertEqual(member['total'],p['groupCounts']['protect'])
 def test_handler_can_read_own_orders_without_data_permission(self):
  client=self.login('handler');p=self.get('workorder',client=client)['pages']['workorder'];self.assertGreater(p['totalOrders'],0)
  self.assertEqual(403,client.get('/api/platform/v2/views/baselib').status_code)
  own=p['orders'][0];self.assertEqual(200,client.get('/api/platform/v2/orders/'+own['id']).status_code)
  foreign=next(o for o in self.get('workorder',limit=200)['pages']['workorder']['orders'] if o['id'] not in {r['id'] for r in self.get('workorder',limit=200,client=client)['pages']['workorder']['orders']})
  self.assertEqual(404,client.get('/api/platform/v2/orders/'+foreign['id']).status_code)
 def test_minimal_mutation_no_snapshot_and_correct_refresh(self):
  base=self.get('baselib');u=base['pages']['baselib']['records'][0];key=uuid.uuid4().hex
  with patch.object(rt,'snapshots',side_effect=AssertionError('No write snapshot')):
   result=self.client.post('/api/platform/orders/create',headers={'X-CloudScope-Response':'minimal'},json={'revision':base['revision'],'requestId':key,'record':{'businessType':'故障检修','clusterId':u['clusterId'],'serviceId':u['serviceId'],'externalId':key,'notes':'模块迁移验证'}})
   self.assertEqual(200,result.status_code,result.data[:400]);data=result.get_json();self.assertNotIn('pages',data)
   self.assertGreater(data['revision'],base['revision']);ident=data['intake']['ids'][0]
   self.assertEqual(200,self.client.get('/api/platform/v2/orders/'+ident).status_code)
   self.assertEqual(1,self.get('workorder',{'id':ident})['pages']['workorder']['paging']['total'])
 def test_invalid_queries_and_options(self):
  self.assertEqual(400,self.client.get('/api/platform/v2/views/profile?limit=201').status_code)
  self.assertEqual(400,self.client.get('/api/platform/v2/views/profile?filters=[]').status_code)
  self.assertEqual(404,self.client.get('/api/platform/v2/views/unknown').status_code)
  r=self.client.get('/api/platform/v2/options/profile?limit=10');self.assertEqual(200,r.status_code);self.assertEqual(10,len(r.get_json()['items']));self.assertTrue(r.get_json()['hasMore'])
 def test_filtered_export_uses_all_matching_rows_without_snapshot(self):
  with patch.object(rt,'snapshots',side_effect=AssertionError('No full export snapshot')):
   for module in ['baselib','profile','workorder','riskServices']:
    result=self.client.post('/api/platform/export',headers={'X-CloudScope-Response':'minimal'},json={'module':module,'filters':{}})
    self.assertEqual(200,result.status_code,result.data[:400]);self.assertGreater(len(result.data.splitlines()),10)
   result=self.client.post('/api/platform/export',headers={'X-CloudScope-Response':'minimal'},json={'module':'profile','ids':['not-allowed']})
   self.assertEqual(403,result.status_code)
 def test_windowed_forecast_matches_unbounded_causal_result(self):
  from simulation import forecasting as fc
  original=fc.series
  with rt.connection() as c:
   for model in ['previous_day','previous_week']:
    body={'object':{'kind':'cluster','id':'CL-001'},'start':'2025-01-18 00:00','end':'2025-01-18 23:00','horizon':24,'metric':'load','model':model}
    ident=c.execute('SELECT id FROM clusters LIMIT 1').fetchone()[0];body['object']['id']=ident
    bounded=fc.forecast(c,body)
    with patch.object(fc,'series',side_effect=lambda conn,members,*window:original(conn,members)):
     reference=fc.forecast(c,body)
    self.assertEqual(reference,bounded)
 def test_summary_cache_observes_mutation_and_role_scope_change(self):
  initial=self.get('profile');p=initial['pages']['profile'];u=p['records'][0];kind='弹性任务' if u['currentType']=='关键服务' else '关键服务'
  result=self.client.post('/api/platform/profiles/review',headers={'X-CloudScope-Response':'minimal'},json={'revision':initial['revision'],'id':u['id'],'type':kind,'notes':'缓存失效验证','actor':'test'})
  self.assertEqual(200,result.status_code,result.data[:500]);after=self.get('profile')['pages']['profile'];delta=-1 if kind=='弹性任务' else 1
  self.assertEqual(p['groupCounts']['protect']+delta,after['groupCounts']['protect'])
  with rt.connection() as c:
   role=json.loads(c.execute("SELECT payload FROM auth_roles WHERE code='SYSTEM_ADMIN'").fetchone()[0]);role['scope']={'type':'REGIONS','regionIds':['晨曦分区'],'clusterIds':[]};c.execute("UPDATE auth_roles SET payload=? WHERE code='SYSTEM_ADMIN'",(rt.j(role),));c.commit()
  restricted=self.get('profile')['pages']['profile'];self.assertEqual(30,restricted['total']);self.assertEqual(30,sum(r['value'] for r in restricted['charts']['distribution']))
 def test_ai_cards_read_without_full_snapshot_or_paid_call(self):
  with patch.object(rt,'snapshots',side_effect=AssertionError('AI must use scene evidence')),patch('ai.provider.generate',side_effect=AssertionError('No paid call')):
   for scene in ['briefing','profile']:
    result=self.client.get('/api/ai/reports/latest',query_string={'scene':scene});self.assertEqual(200,result.status_code,result.data[:400]);self.assertIsNone(result.get_json()['report'])
 def test_admin_and_alarm_paths_without_full_snapshot(self):
  balance=self.get('balance');record=next(r for r in balance['pages']['balance']['records'] if r['kind']=='cluster' and r['status']=='待确认')
  with patch.object(rt,'snapshots',side_effect=AssertionError('No admin/alarm full snapshot')):
   result=self.client.get('/api/admin/dashboard');self.assertEqual(200,result.status_code,result.data[:400])
   result=self.client.get('/api/admin/account');self.assertEqual(200,result.status_code,result.data[:400])
   result=self.client.post('/api/platform/alarms/action',headers={'X-CloudScope-Response':'minimal'},json={'revision':balance['revision'],'id':record['id'],'action':'confirm','actor':'test','data':{}})
   self.assertEqual(200,result.status_code,result.data[:400]);self.assertNotIn('pages',result.get_json())

if __name__=='__main__':unittest.main()
