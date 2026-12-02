"""AI integration contracts: isolated DB and mocked provider, no billed calls."""
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import server as api
from ai import evidence, provider, service, profile_groups
from simulation import runtime as rt

ROOT = Path(__file__).resolve().parents[1]

def fake_generate(packet):
    alias = packet['context']['priority_order'][0]
    item = next(e for e in packet['evidence'] if e['entity'] == alias)
    return {'summary':'应结合历史观测和业务状态复核重点对象。', 'findings':[
        {'title':'优先核对异常及处置', 'interpretation':'当前规则和采样存在可供复核的记录。',
         'entity_refs':[alias], 'evidence_ids':[item['id']], 'recommendation':'查看证据后进入现有业务流程。',
         'limitation':'仿真历史数据，需运维复核。'}], 'limitations':['不能代表实时运行。']}, {'total_tokens':100}, 'mock-only'

class AiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.base = Path(cls.tmp.name)
        cls.seed = cls.base / 'seed'
        subprocess.run([sys.executable, str(ROOT/'server/simulation/generate.py'), '--clusters','8','--services-per-cluster','15','--days','8','--output',str(cls.seed)], check=True, capture_output=True)
        cls.saved = {k: os.environ.get(k) for k in ['CLOUDSCOPE_SIMULATION_DIR','CLOUDSCOPE_RUNTIME_DB_PATH']}
        os.environ['CLOUDSCOPE_SIMULATION_DIR'] = str(cls.seed)

    @classmethod
    def tearDownClass(cls):
        for k,v in cls.saved.items():
            if v is None:os.environ.pop(k,None)
            else:os.environ[k]=v
        cls.tmp.cleanup()

    def setUp(self):
        os.environ['CLOUDSCOPE_RUNTIME_DB_PATH'] = str(self.base/(self._testMethodName+'.sqlite3'))
        self.client = self.login('admin')
        self.provider = patch.object(provider,'generate',side_effect=fake_generate)
        self.generate = self.provider.start()
        self.config = patch.object(provider,'configured',return_value=True)
        self.config.start()
        self.addCleanup(self.provider.stop);self.addCleanup(self.config.stop)

    def login(self,name):
        client=api.app.test_client()
        result=client.post('/api/auth/login',json={'username':name,'password':'CloudScopeDemo!2026' if name=='admin' else 'CloudScopeDemo!2026'})
        self.assertEqual(200,result.status_code)
        return client

    def create(self,scene='cluster',**params):
        response=self.client.post('/api/ai/reports',json={'scene':scene,**({'clusterId':'CL-001'} if scene=='cluster' else {}),**params})
        self.assertEqual(200,response.status_code,response.get_json())
        return response.get_json()

    def test_anonymous_and_invalid_scene(self):
        c=api.app.test_client()
        self.assertEqual(401,c.get('/api/ai/reports/latest?scene=briefing').status_code)
        self.assertEqual(401,c.get('/api/ai/reports/unknown').status_code)
        self.assertEqual(401,c.post('/api/ai/reports',json={'scene':'briefing'}).status_code)
        self.assertEqual(400,self.client.post('/api/ai/reports',json={'scene':{}}).status_code)

    def test_unexpected_read_error_returns_json(self):
        with patch.object(service, 'latest', side_effect=RuntimeError('internal details must stay on server')):
            response=self.client.get('/api/ai/reports/latest?scene=briefing')
        self.assertEqual(500,response.status_code)
        self.assertTrue(response.is_json)
        self.assertNotIn('internal details',response.get_data(as_text=True))
        self.assertIn('message',response.get_json())

    def test_report_persistence_and_no_repeat_call(self):
        report=self.create()
        again=self.create()
        self.assertEqual(report['id'],again['id']);self.assertTrue(again['cached']);self.assertEqual(1,self.generate.call_count)
        loaded=self.client.get('/api/ai/reports/'+report['id']).get_json()
        self.assertEqual(report['result'],loaded['result'])
        latest=self.client.get('/api/ai/reports/latest?scene=cluster&clusterId=CL-001').get_json()
        self.assertEqual(report['id'],latest['report']['id'])
        with rt.connection() as c:self.assertEqual('completed',c.execute('SELECT status FROM ai_reports').fetchone()[0])

    def test_regional_authorization_and_owner_isolation(self):
        report=self.create()
        regional=self.login('analyst')
        data=regional.get('/api/platform/bootstrap').get_json()
        allowed={s['id'] for s in data['pages']['dynamic']['clusters']}
        foreign=next('CL-'+str(i).zfill(3) for i in range(1,9) if 'CL-'+str(i).zfill(3) not in allowed)
        self.assertEqual(403,regional.post('/api/ai/reports',json={'scene':'cluster','clusterId':foreign}).status_code)
        self.assertEqual(404,regional.get('/api/ai/reports/'+report['id']).status_code)
        self.assertEqual(403,self.login('handler').post('/api/ai/reports',json={'scene':'cluster','clusterId':'CL-001'}).status_code)

    def test_scope_change_hides_saved_report(self):
        report=self.create()
        with rt.connection() as c:
            r=c.execute("SELECT payload FROM auth_users WHERE username='admin'").fetchone();u=json.loads(r[0]);u['scope']={'type':'REGIONS','regionIds':['晨曦分区'],'clusterIds':[]};c.execute('UPDATE auth_users SET payload=? WHERE id=?',(rt.j(u),u['id']));c.commit()
        self.assertEqual(404,self.client.get('/api/ai/reports/'+report['id']).status_code)

    def test_bad_evidence_and_new_numbers_rejected(self):
        def bad(packet):
            result,usage,ident=fake_generate(packet);result['findings'][0]['evidence_ids']=['FAKE'];return result,usage,ident
        self.generate.side_effect=bad
        response=self.client.post('/api/ai/reports',json={'scene':'cluster','clusterId':'CL-001'})
        self.assertEqual(502,response.status_code);self.assertEqual('failed',response.get_json()['status']);self.assertNotIn('result',response.get_json())
        with self.client.application.test_request_context('/'):
            packet={'evidence':[{'id':'E001','entity':'T001','value':20}], 'context':{'priority_order':['T001']}}
            result,_,_=fake_generate(packet);result['summary']='预计改善9999999%'
            with self.assertRaises(rt.BusinessError):service.validate(result,packet,{'T001':{}})

    def test_role_scope_change_hides_cached_report(self):
        report=self.create()
        with rt.connection() as c:
            role=json.loads(c.execute("SELECT payload FROM auth_roles WHERE code='SYSTEM_ADMIN'").fetchone()[0])
            role['scope']={'type':'REGIONS','regionIds':['晨曦分区'],'clusterIds':[]};role['version']+=1
            c.execute("UPDATE auth_roles SET payload=? WHERE code='SYSTEM_ADMIN'",(rt.j(role),));c.commit()
        self.assertEqual(404,self.client.get('/api/ai/reports/'+report['id']).status_code)
        latest=self.client.get('/api/ai/reports/latest?scene=cluster&clusterId=CL-001')
        self.assertEqual(200,latest.status_code);self.assertIsNone(latest.get_json()['report'])

    def test_provider_failure_is_persisted_without_fake_result(self):
        self.generate.side_effect=rt.BusinessError('连接百炼失败',502)
        response=self.client.post('/api/ai/reports',json={'scene':'briefing'})
        self.assertEqual(502,response.status_code);self.assertEqual('failed',response.get_json()['status'])
        self.assertEqual('连接百炼失败',response.get_json()['error']);self.assertNotIn('result',response.get_json())

    def test_payload_whitelist_and_revision_invalidation(self):
        report=self.create('briefing')
        packet=self.generate.call_args.args[0];raw=json.dumps(packet,ensure_ascii=False)
        for field in ['simulatedNode','simulationParameters','serviceName','address','assetId','password']:
            self.assertNotIn(field,raw)
        with rt.connection() as c:c.execute("UPDATE metadata SET value=CAST(value AS INTEGER)+1 WHERE key='runtime_revision'");c.commit()
        self.assertTrue(self.client.get('/api/ai/reports/'+report['id']).get_json()['stale'])

    def test_profile_groups_persist_filters_cache_and_revision(self):
        report = self.create('profile', group='protect')
        packet = self.generate.call_args.args[0]
        data = self.client.get('/api/platform/bootstrap').get_json()
        profiles = data['pages']['profile']['records']
        self.assertEqual(sum(r['currentType']=='关键服务' for r in profiles), packet['context']['filtered_user_count'])
        self.assertIn('PROTECT', packet['entities'])
        self.assertEqual('protect', report['entities']['PROTECT']['query']['group'])
        self.assertEqual('/profile', report['entities']['PROTECT']['path'])
        self.assertEqual('database', report['summarySource'])
        self.assertIn('群体可重叠', report['result']['summary'])
        self.assertEqual(report['id'], self.create('profile', group='protect')['id'])
        self.assertEqual(1, self.generate.call_count)
        other = self.create('profile', group='adjustable')
        self.assertNotEqual(report['id'], other['id'])
        latest = self.client.get('/api/ai/reports/latest?scene=profile&group=protect').get_json()
        self.assertEqual(report['id'], latest['report']['id'])
        self.assertIsNone(self.client.get('/api/ai/reports/latest?scene=profile').get_json()['report'])
        row = next(r for r in profiles if r['currentType']=='关键服务')
        changed = self.client.post('/api/platform/profiles/review', json={'revision':data['revision'], 'id':row['id'], 'type':'常规服务', 'actor':'测试校验员', 'notes':'群体报告联调'})
        self.assertEqual(200, changed.status_code, changed.get_json())
        self.assertTrue(self.client.get('/api/ai/reports/'+report['id']).get_json()['stale'])

    def test_profile_packet_excludes_identities_even_with_search(self):
        row = self.client.get('/api/platform/bootstrap').get_json()['pages']['profile']['records'][0]
        self.create('profile', search=row['serviceName'], cluster=row['clusterName'])
        packet = self.generate.call_args.args[0]
        raw = json.dumps(packet, ensure_ascii=False)
        for value in [row['serviceName'], row['serviceId'], row['clusterName'], 'serviceName', 'serviceId', 'address', 'reviewNotes', 'simulatedNode', 'simulationParameters', 'password']:
            self.assertNotIn(value, raw)
        self.assertEqual(1, packet['context']['filtered_user_count'])
        self.assertIn('search', packet['context']['filter_fields_applied'])
        self.assertNotIn('active_risk_rules', packet['context'])

    def test_profile_permission_region_filter_and_owner_isolation(self):
        denied = self.login('handler').post('/api/ai/reports', json={'scene':'profile'})
        self.assertEqual(403, denied.status_code)
        admin = self.client
        own_report = self.create('profile')
        self.client = self.login('analyst')
        report = self.create('profile')
        packet = self.generate.call_args.args[0]
        self.assertEqual(30, packet['context']['filtered_user_count'])
        self.assertEqual(404, self.client.get('/api/ai/reports/'+own_report['id']).status_code)
        self.assertEqual(404, admin.get('/api/ai/reports/'+report['id']).status_code)
        foreign = next(r for r in admin.get('/api/platform/bootstrap').get_json()['pages']['profile']['records'] if r['region']!='晨曦分区')
        self.assertEqual(403, self.client.post('/api/ai/reports', json={'scene':'profile', 'cluster':foreign['clusterName']}).status_code)

    def test_profile_invalid_empty_filters_and_failed_provider(self):
        for params in [{'group':'other'}, {'loadType':{}}, {'search':'x'*101}, {'search':'NOT_A_REAL_USER'}, {'cluster':'不存在集群'}]:
            r = self.client.post('/api/ai/reports', json={'scene':'profile', **params})
            self.assertEqual(400, r.status_code, r.get_json())
        self.assertEqual(0, self.generate.call_count)
        self.generate.side_effect = rt.BusinessError('千问测试失败',502)
        r = self.client.post('/api/ai/reports', json={'scene':'profile'})
        self.assertEqual(502, r.status_code)
        self.assertEqual('failed', r.get_json()['status'])
        self.assertNotIn('result', r.get_json())

    def test_profile_aggregate_peak_and_review_are_not_fabricated(self):
        template = self.client.get('/api/platform/bootstrap').get_json()['pages']['profile']['records'][0]
        a,b = copy.deepcopy(template), copy.deepcopy(template)
        for row in [a,b]:
            row.update(currentType='关键服务', checkStatus='已确认', continuityRequired=True, verifiedNode='A', series96=[0]*96)
        a['series96'][0]=10; b['series96'][1]=20
        ev=evidence.Evidence();ev.entity('ALL','ALL','筛选群体','/profile',{})
        profile_groups.add_evidence(ev,[a,b],{},'2025-01-18',1)
        peak=next(r for r in ev.rows if r['entity']=='PROTECT' and r['label']=='有完整采样成员的典型日同时峰值资源负载')
        self.assertEqual(20, peak['value'])
        a.update(currentType='常规服务', originalType='关键服务', checkStatus='已修正')
        self.assertFalse(profile_groups.review_reasons(a))
        a.update(features=None, series96=[])
        self.assertTrue(profile_groups.matches_group(a,'review'))
        ev=evidence.Evidence();ev.entity('ALL','ALL','筛选群体','/profile',{})
        profile_groups.add_evidence(ev,[a],{},'2025-01-18',1)
        self.assertIsNone(next(r for r in ev.rows if r['entity']=='REVIEW' and r['label']=='典型日资源负载统计')['value'])

    def test_profile_does_not_invent_trial_or_protection_gates(self):
        for suggestion in ['仅已校验服务可进入容量试算。', '不得将待校验服务纳入保障名单。']:
            def gated(packet, text=suggestion):
                result,usage,ident=fake_generate(packet)
                result['findings'][0]['recommendation']=text
                return result,usage,ident
            self.generate.side_effect=gated
            r=self.client.post('/api/ai/reports',json={'scene':'profile'})
            self.assertEqual(502,r.status_code)
            self.assertIn('不应限制试算准入',r.get_json()['error'])
            self.assertNotIn('result',r.get_json())

    def test_saved_plan_authorization_and_staleness(self):
        body={'revision':0,'form':{'type':'部署','serviceId':'AI_TEST_NEW','serviceName':'AI测试服务','clusterId':'CL-001','placement':'单节点','proposedNode':'A','requestedLoad':3,'existingLoad':0,'equipment':'在线业务','commission':'2025-01-19T00:00','loadType':'常规服务','period':4},'conditions':{'kind':'cluster','objectId':'CL-001','metric':'load','model':'previous_day','start':'2025-01-18T00:00','end':'2025-01-18T23:00','horizon':4}}
        predicted=self.client.post('/api/platform/business/predict',json=body)
        self.assertEqual(200,predicted.status_code,predicted.get_json());run=predicted.get_json()
        report=self.create('plan',runId=run['id'])
        packet=self.generate.call_args.args[0]
        self.assertNotIn('active_risk_rules',packet['context'])
        self.assertIn('metric_boundary',packet['context'])
        self.assertEqual(200,self.client.get('/api/platform/business/runs/'+run['id']).status_code)
        self.assertNotEqual(200,self.login('analyst').get('/api/platform/business/runs/'+run['id']).status_code)
        self.assertTrue(report['evidence'])
        with rt.connection() as c:c.execute("UPDATE metadata SET value='1' WHERE key='runtime_revision'");c.commit()
        self.assertEqual(409,self.client.post('/api/ai/reports',json={'scene':'plan','runId':run['id']}).status_code)

if __name__=='__main__':unittest.main()
