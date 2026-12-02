"""Authorization and bounded-work contracts for the incremental read API."""
import hashlib,json,os,subprocess,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import server as api
import authorization as auth
from simulation import runtime as rt

class ScaleReadTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.temp=tempfile.TemporaryDirectory();cls.base=Path(cls.temp.name);cls.seed=cls.base/'seed'
  subprocess.run([sys.executable,str(Path(__file__).parent/'simulation/generate.py'),'--clusters','8','--services-per-cluster','15','--days','8','--output',str(cls.seed)],check=True,capture_output=True)
  cls.saved={k:os.environ.get(k) for k in ['CLOUDSCOPE_SIMULATION_DIR','CLOUDSCOPE_RUNTIME_DB_PATH']};os.environ['CLOUDSCOPE_SIMULATION_DIR']=str(cls.seed)
  cls.digest=hashlib.sha256((cls.seed/'simulation.sqlite3').read_bytes()).hexdigest()
 @classmethod
 def tearDownClass(cls):
  assert cls.digest==hashlib.sha256((cls.seed/'simulation.sqlite3').read_bytes()).hexdigest()
  for key,value in cls.saved.items():
   if value is None:os.environ.pop(key,None)
   else:os.environ[key]=value
  cls.temp.cleanup()
 def setUp(self):
  os.environ['CLOUDSCOPE_RUNTIME_DB_PATH']=str(self.base/(self._testMethodName+'.sqlite3'));self.client=self.login('admin')
 def login(self,name):
  client=api.app.test_client();self.assertEqual(200,client.post('/api/auth/login',json={'username':name,'password':'CloudScopeDemo!2026'}).status_code);return client
 def test_keyset_pages_no_full_snapshot_or_full_service_load(self):
  ids=[];cursor=''
  with patch.object(rt,'snapshots',side_effect=AssertionError('full snapshot forbidden')),patch.object(rt,'active_users',side_effect=AssertionError('full table forbidden')):
   while True:
    response=self.client.get('/api/platform/v2/services',query_string={'limit':17,'after':cursor});self.assertEqual(200,response.status_code)
    data=response.get_json();self.assertLessEqual(len(data['items']),17);ids.extend(row['id'] for row in data['items']);cursor=data['nextCursor']
    self.assertNotIn('simulationParameters',data['items'][0]);self.assertIn('Server-Timing',response.headers)
    if not cursor:break
  self.assertEqual(120,len(ids));self.assertEqual(sorted(set(ids)),ids)
 def test_regional_scope_matches_existing_contract(self):
  client=self.login('analyst');rows=client.get('/api/platform/v2/services?limit=200').get_json()['items']
  self.assertEqual(30,len(rows));self.assertTrue(all(row['region']=='晨曦分区' for row in rows))
  foreign=next(s['id'] for s in json.loads((self.seed/'pages/baselib.json').read_text(encoding='utf-8'))['data']['records'] if s['region']!='晨曦分区')
  self.assertEqual(404,client.get('/api/platform/v2/telemetry',query_string={'serviceId':foreign,'start':'2025-01-18','end':'2025-01-19'}).status_code)
 def test_telemetry_aggregates_actual_window_and_half_open_range(self):
  query={'serviceId':'SV-000004','start':'2025-01-18','end':'2025-01-19','bucketMinutes':60}
  response=self.client.get('/api/platform/v2/telemetry',query_string=query);self.assertEqual(200,response.status_code);data=response.get_json()
  self.assertEqual(24,len(data['items']));self.assertEqual(96,sum(row['samples'] for row in data['items']))
  with rt.connection() as c:expected=c.execute("SELECT AVG(cpu_used) FROM service_samples WHERE service_id=? AND time>=? AND time<?",('SV-000004','2025-01-18 00:00:00','2025-01-18 01:00:00')).fetchone()[0]
  self.assertAlmostEqual(expected,data['items'][0]['cpuUsed'])
 def test_invalid_bounds_and_unauthenticated_reads(self):
  self.assertEqual(401,api.app.test_client().get('/api/platform/v2/services').status_code)
  self.assertEqual(403,self.login('handler').get('/api/platform/v2/services').status_code)
  for limit in ['0','201','invalid']:self.assertEqual(400,self.client.get('/api/platform/v2/services',query_string={'limit':limit}).status_code)
  for values in [{'start':'2025-01-19','end':'2025-01-18'},{'start':'2024-01-01','end':'2025-01-19'},{'start':'2025-01-18Z','end':'bad'},{'start':'2025-01-18','end':'2025-01-19','bucketMinutes':17}]:
   self.assertEqual(400,self.client.get('/api/platform/v2/telemetry',query_string={'serviceId':'SV-000004',**values}).status_code)
 def test_read_does_not_write_monitor_rows(self):
  with rt.connection() as c:before=c.execute('SELECT COUNT(*) FROM monitor_checks').fetchone()[0]
  self.assertEqual(200,self.client.get('/api/platform/v2/services').status_code)
  with rt.connection() as c:self.assertEqual(before,c.execute('SELECT COUNT(*) FROM monitor_checks').fetchone()[0])
 def test_self_scope_matches_assigned_order_visibility(self):
  with rt.connection() as c:
   row=c.execute("SELECT payload FROM auth_users WHERE username='analyst'").fetchone();user=json.loads(row[0]);user['scope']={'type':'SELF','regionIds':[],'clusterIds':[]};user['workerId']=rt.payloads(c,'workers')[0]['id'];c.execute("UPDATE auth_users SET payload=? WHERE username='analyst'",(rt.j(user),));c.commit()
   principal=auth.public_user(c,user);expected=auth.access(c,principal,'data:view')['services']
  rows=self.login('analyst').get('/api/platform/v2/services?limit=200').get_json()['items'];self.assertEqual(expected,{r['id'] for r in rows})
