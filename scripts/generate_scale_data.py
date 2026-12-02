"""Extend only independently synthesized demo telemetry into isolated cases.

Demand/queued/used CPU and node utilization share a bounded deterministic daily
factor, preserving cluster/service conservation and heterogeneous capacities.
It is a repeatable load generator, not a claim of real production variability.
"""
import argparse,json,sqlite3,shutil,time
from contextlib import closing
from datetime import date,timedelta
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def build_case(seed,output,days):
    started=time.perf_counter()
    manifest=json.loads((seed/'manifest.json').read_text(encoding='utf-8'));meta=manifest['meta']
    if meta.get('simulationOnly') is not True:raise ValueError('Only synthetic seed datasets are accepted')
    if days<meta['days']:raise ValueError('days must be at least the seed history length')
    if output.exists():raise FileExistsError('Output exists; nothing overwritten: '+str(output))
    if shutil.disk_usage(output.parent).free<3*1024**3:raise RuntimeError('At least 3 GiB free space is required')
    output.mkdir();shutil.copytree(seed/'pages',output/'pages')
    if (seed/'attachments').is_dir():shutil.copytree(seed/'attachments',output/'attachments')
    with closing(sqlite3.connect('file:'+ (seed/'simulation.sqlite3').as_posix()+'?mode=ro',uri=True)) as source,closing(sqlite3.connect(output/'simulation.sqlite3')) as c:
        source.backup(c);c.execute('PRAGMA foreign_keys=ON');c.execute('PRAGMA synchronous=FULL')
        first=date.fromisoformat(meta['startDate']);new_start=date.fromisoformat(meta['asOf'])-timedelta(days=days-1)
        fields={}
        scalable={'requested_cpu','queued_cpu','cpu_used','cpu_a','cpu_b','cpu_c','util_a_pct','util_b_pct','util_c_pct','utilization_pct'}
        for table in ['service_samples','cluster_samples','pool_samples']:
            columns=[row[1] for row in c.execute('PRAGMA table_info('+table+')')];fields[table]=columns
            c.execute('CREATE TEMP TABLE tpl_'+table+' AS SELECT * FROM '+table+' WHERE time>=? AND time<?',(str(first),str(first+timedelta(days=1))))
        for offset in range((first-new_start).days):
            day=new_start+timedelta(days=offset);factor=.85+.3*(offset%17)/16
            with c:
                for table,columns in fields.items():
                    expressions=["(? || substr(time,11))" if col=='time' else 'ROUND('+col+'*?,6)' if col in scalable else col for col in columns]
                    params=[]
                    for col in columns:
                        if col=='time':params.append(str(day))
                        elif col in scalable:params.append(factor)
                    c.execute('INSERT INTO '+table+' SELECT '+','.join(expressions)+' FROM tpl_'+table,params)
            if offset%30==0:print(output.name+': added '+str(offset+1)+' days',flush=True)
        new_meta={**meta,'days':days,'startDate':str(new_start),'scaleSynthetic':True}
        with c:
            for key,value in new_meta.items():c.execute('INSERT OR REPLACE INTO metadata VALUES (?,?)',(key,json.dumps(value,ensure_ascii=False)))
        counts={table:c.execute('SELECT COUNT(*) FROM '+table).fetchone()[0] for table in fields}
        services=c.execute('SELECT COUNT(*) FROM services').fetchone()[0]
        assert counts['service_samples']==services*days*96
        assert not c.execute('PRAGMA foreign_key_check').fetchall()
        check=c.execute('SELECT COUNT(*) FROM service_samples WHERE cpu_used<0 OR queued_cpu<0 OR queued_cpu>requested_cpu').fetchone()[0]
        assert check==0
        c.execute('ANALYZE');c.commit()
    for path in (output/'pages').glob('*.json'):
        payload=json.loads(path.read_text(encoding='utf-8'));payload['meta']=new_meta;path.write_text(json.dumps(payload,ensure_ascii=False),encoding='utf-8')
    result={'meta':new_meta,'counts':{**manifest['counts'],**counts},'generationSeconds':round(time.perf_counter()-started,2),'databaseBytes':(output/'simulation.sqlite3').stat().st_size,'syntheticOnly':True,'serviceCount':services,'validation':{'foreignKeys':True,'queueBounds':True,'expectedRows':True},'limitations':['Repeated typical-day shapes with bounded deterministic scaling; not independent production observations.','Entity count is held constant to isolate telemetry-history growth.']}
    (output/'manifest.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'case':output.name,'rows':counts['service_samples'],'MiB':round(result['databaseBytes']/1024**2,1),'seconds':result['generationSeconds']}),flush=True)
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--seed-folder',type=Path,default=ROOT/'data/public_demo_v3');p.add_argument('--output',type=Path,default=ROOT/'artifacts/performance/datasets');p.add_argument('--days',nargs='+',type=int,default=[14,30,150]);args=p.parse_args()
    if any(not 14<=d<=730 for d in args.days):p.error('days must be between14 and730')
    args.output.mkdir(parents=True,exist_ok=True)
    for days in args.days:build_case(args.seed_folder.resolve(),args.output.resolve()/('days-'+str(days)),days)
