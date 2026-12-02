"""Validate synthetic resource telemetry without external or original data."""
import json,sqlite3,math
from pathlib import Path
from contextlib import closing

def validate(folder):
 folder=Path(folder);errors=[];checks=0
 def check(condition,message):
  nonlocal checks
  checks+=1
  if not condition:errors.append(message)
 with closing(sqlite3.connect(folder/'simulation.sqlite3')) as c:
  check(not c.execute('PRAGMA foreign_key_check').fetchall(),'foreign-key consistency')
  clusters=[json.loads(row[0]) for row in c.execute('SELECT payload FROM clusters')]
  for cluster in clusters:
   caps=cluster['nodeCapacityCpu']
   check(math.isclose(sum(caps),cluster['totalCapacityCpu'],abs_tol=.00001),'capacity sum')
   for row in c.execute('SELECT cpu_used,cpu_a,cpu_b,cpu_c,util_a_pct,util_b_pct,util_c_pct,utilization_skew_pct FROM cluster_samples WHERE cluster_id=?',(cluster['id'],)):
    cpu,*rest=row;nodes=rest[:3];rates=rest[3:6];skew=rest[6]
    check(math.isclose(cpu,sum(nodes),abs_tol=.00002),'CPU conservation')
    check(all(v>=0 for v in nodes),'nonnegative CPU')
    check(all(math.isclose(v/caps[i]*100,rates[i],abs_tol=.00002) for i,v in enumerate(nodes)),'capacity-normalized utilization')
    expected=(max(rates)-min(rates))/max(rates)*100 if max(rates)>0 else 0
    check(math.isclose(skew,expected,abs_tol=.00002),'normalized skew')
  check(c.execute('SELECT COUNT(*) FROM service_samples WHERE queued_cpu<0 OR queued_cpu>requested_cpu OR cpu_used<0').fetchone()[0]==0,'queue demand bounds')
  check(c.execute('SELECT COUNT(*) FROM service_samples WHERE latency_a_ms<=0 OR latency_b_ms<=0 OR latency_c_ms<=0').fetchone()[0]==0,'positive latency')
  for cluster in clusters:check(cluster['region'] in ['晨曦分区','星河分区','远帆分区','流光分区'],'fictional zone')
  records=json.loads((folder/'pages/balance.json').read_text(encoding='utf-8'))['data']['records']
  for record in records:
   if record['kind']!='cluster':continue
   stored=list(c.execute('SELECT utilization_skew_pct FROM cluster_samples WHERE cluster_id=? AND time>=? ORDER BY time',(record['id'],record['samples'][0]['time'])))
   check(all(math.isclose(s['balance'],v[0],abs_tol=.00001) for s,v in zip(record['samples'],stored)),'API sample consistency')
 return {'passed':not errors,'checks':checks,'errors':errors,'syntheticOnly':True}
