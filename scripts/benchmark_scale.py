"""Closed-loop HTTP baseline and bounded-read benchmark on localhost only."""
import argparse,concurrent.futures,collections,http.client,json,math,os,socket,sqlite3,statistics,subprocess,sys,threading,time,uuid
from contextlib import closing
from datetime import date,timedelta
from pathlib import Path
from urllib.parse import urlencode
import psutil
ROOT=Path(__file__).resolve().parents[1]

def percentile(values,p):
    if not values:return None
    values=sorted(values);position=(len(values)-1)*p;low=math.floor(position);high=math.ceil(position)
    return round(values[low]+(values[high]-values[low])*(position-low),3)

def one(conn,path,cookie,body=None):
    headers={'Accept':'application/json'}
    if cookie:headers['Cookie']=cookie
    if body is not None:headers['Content-Type']='application/json'
    started=time.perf_counter();conn.request('GET' if body is None else 'POST',path,body=json.dumps(body) if body is not None else None,headers=headers)
    response=conn.getresponse();data=response.read();elapsed=(time.perf_counter()-started)*1000
    return response.status,data,elapsed,response.getheader('Set-Cookie')

def load(port,path,concurrency,count,cookie,shape,ids=None):
    latencies=[];sizes=[];statuses=collections.Counter();lock=threading.Lock()
    def worker(worker_id):
        conn=http.client.HTTPConnection('127.0.0.1',port,timeout=45)
        for index in range(worker_id,count,concurrency):
            target=path.replace('{service}',ids[index%len(ids)]) if ids else path
            started=time.perf_counter()
            try:
                status,data,elapsed,_=one(conn,target,cookie)
                if status==200:
                    payload=json.loads(data)
                    if shape not in payload:status='invalid-body'
                size=len(data)
            except Exception as e:
                status=type(e).__name__;elapsed=(time.perf_counter()-started)*1000;size=0;conn.close();conn=http.client.HTTPConnection('127.0.0.1',port,timeout=45)
            with lock:statuses[str(status)]+=1;latencies.append(elapsed);sizes.append(size)
        conn.close()
    started=time.perf_counter()
    with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as pool:list(pool.map(worker,range(concurrency)))
    seconds=time.perf_counter()-started;success=statuses['200']
    return {'concurrency':concurrency,'requests':count,'success':success,'errors':count-success,'statuses':dict(statuses),'seconds':round(seconds,3),
            'successRps':round(success/seconds,3),'p50Ms':percentile(latencies,.5),'p95Ms':percentile(latencies,.95),'p99Ms':percentile(latencies,.99),'maxMs':round(max(latencies),3),'meanResponseBytes':round(statistics.mean(sizes)),
            'latencyIncludesErrors':True,'loadModel':'closed-loop, fixed worker count, no browser/proxy'}

def sql_window(seed,ident,start,end):
    db=seed/'simulation.sqlite3';times={};outputs={};plans={}
    with closing(sqlite3.connect('file:'+db.as_posix()+'?mode=ro',uri=True)) as c:
        for name,extra,params in [('unbounded','',[ident]),('windowed',' AND time>=? AND time<?',[ident,start,end])]:
            query="SELECT substr(time,1,13) hour,AVG(cpu_used) FROM service_samples WHERE service_id=?"+extra+' GROUP BY hour ORDER BY hour'
            plans[name]=[row[3] for row in c.execute('EXPLAIN QUERY PLAN '+query,params)]
            runs=[]
            for _ in range(5):
                began=time.perf_counter();rows=c.execute(query,params).fetchall();runs.append((time.perf_counter()-began)*1000)
            times[name]={'p50Ms':percentile(runs,.5),'p95Ms':percentile(runs,.95),'queryRows':len(rows),'repetitions':5};outputs[name]=rows
        filtered=[row for row in outputs['unbounded'] if start[:13]<=row[0]<end[:13]]
        assert filtered==outputs['windowed'],'SQL variants must return the same requested window'
    return {'measurements':times,'sameWindowValues':True,'plans':plans}

def mixed_probe(port,cookie,service,runtime):
    """One real HTTP write burst, then conflict recovery and persistence checks.

    This probes optimistic concurrency correctness, not sustained write capacity.
    All eight writers intentionally submit the same observed global revision.
    """
    def call(path,body=None):
        conn=http.client.HTTPConnection('127.0.0.1',port,timeout=60)
        try:
            status,data,elapsed,_=one(conn,path,cookie,body)
            return status,json.loads(data),elapsed
        finally:conn.close()
    _,page,_=call('/api/platform/v2/services?limit=1');revision=page['revision']
    with closing(sqlite3.connect(runtime)) as c:before=c.execute('SELECT COUNT(*) FROM work_orders').fetchone()[0]
    bodies=[{'revision':revision,'requestId':uuid.uuid4().hex,'record':{'businessType':'故障检修','clusterId':service['clusterId'],'serviceId':service['serviceId'],
            'externalId':'LOAD-'+uuid.uuid4().hex,'notes':'隔离并发测试工单'}} for _ in range(8)]
    barrier=threading.Barrier(24)
    def writer(index):
        barrier.wait();status,payload,elapsed=call('/api/platform/orders/create',bodies[index])
        return index,status,elapsed
    def reader(index):
        barrier.wait();rows=[]
        for _ in range(16):
            status,payload,elapsed=call('/api/platform/v2/services?limit=50');rows.append((status,elapsed))
        return rows
    with concurrent.futures.ThreadPoolExecutor(max_workers=24) as pool:
        writes=[pool.submit(writer,i) for i in range(8)];reads=[pool.submit(reader,i) for i in range(16)]
        written=[f.result() for f in writes];read=[row for f in reads for row in f.result()]
    recoveries=[]
    for index,status,_ in written:
        if status==409:
            _,page,_=call('/api/platform/v2/services?limit=1');bodies[index]['revision']=page['revision']
            result,_,elapsed=call('/api/platform/orders/create',bodies[index]);recoveries.append({'status':result,'ms':round(elapsed,3)})
    duplicate_status,duplicate,_=call('/api/platform/orders/create',bodies[0])
    with closing(sqlite3.connect(runtime)) as c:
        after=c.execute('SELECT COUNT(*) FROM work_orders').fetchone()[0]
        distinct=c.execute("SELECT COUNT(DISTINCT order_id) FROM order_intake_refs WHERE reference LIKE 'LOAD-%'").fetchone()[0]
    return {'description':'8 writers with same revision + 16 readers; one burst, not sustained throughput',
            'initialWriteStatuses':dict(collections.Counter(str(row[1]) for row in written)),
            'writeP95Ms':percentile([row[2] for row in written],.95),
            'readRequests':len(read),'readStatuses':dict(collections.Counter(str(row[0]) for row in read)),
            'readP95Ms':percentile([row[1] for row in read],.95),'conflictRecoveries':recoveries,
            'persistedNewOrders':after-before,'uniqueExternalOrders':distinct,
            'duplicateStatus':duplicate_status,'duplicateWasCached':duplicate.get('intake',{}).get('cached',False),
            'passed':after-before==8 and distinct==8 and duplicate_status==200 and duplicate.get('intake',{}).get('cached') is True
                     and all(row[1] in [200,409] for row in written) and all(row[0]==200 for row in read)}

def run_case(seed,out,levels,baseline=True,wal=True,mixed=False,ui=False):
    manifest=json.loads((seed/'manifest.json').read_text(encoding='utf-8'));case=seed.name;case_out=out/case;case_out.mkdir()
    with closing(socket.socket()) as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    env={**os.environ,'CLOUDSCOPE_SIMULATION_DIR':str(seed),'CLOUDSCOPE_RUNTIME_DB_PATH':str(case_out/'runtime.sqlite3')}
    command=[sys.executable,str(ROOT/'server/serve_performance.py'),'--port',str(port),'--threads','16']+(['--wal'] if wal else [])
    flags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0
    with (case_out/'server.log').open('w',encoding='utf-8') as log:
        startup=time.perf_counter();process=subprocess.Popen(command,env=env,cwd=ROOT,stdout=log,stderr=log,creationflags=flags)
        monitor=psutil.Process(process.pid);stop=threading.Event();rss=[]
        def tree():
            return [monitor,*monitor.children(recursive=True)]
        def cpu_seconds():
            return sum(p.cpu_times().user+p.cpu_times().system for p in tree())
        def memory():
            while not stop.wait(.1):
                try:rss.append(sum(p.memory_info().rss for p in tree()))
                except psutil.Error:return
        memory_thread=threading.Thread(target=memory,daemon=True);memory_thread.start()
        try:
            deadline=time.monotonic()+60;cookie=None
            while time.monotonic()<deadline:
                if process.poll() is not None:raise RuntimeError('Benchmark server exited; inspect '+case+'/server.log')
                try:
                    conn=http.client.HTTPConnection('127.0.0.1',port,timeout=3)
                    status,body,_,header=one(conn,'/api/auth/login',None,{'username':'admin','password':'CloudScopeDemo!2026'});conn.close()
                    if status==200:cookie=header.split(';')[0];break
                except (OSError,http.client.HTTPException):pass
                time.sleep(.2)
            if not cookie:raise RuntimeError('Benchmark server startup/login timed out')
            startup_seconds=time.perf_counter()-startup
            cpu_start=cpu_seconds();wall_start=time.perf_counter()
            ids=[row['id'] for row in json.loads((seed/'pages/baselib.json').read_text(encoding='utf-8'))['data']['records']]
            day=manifest['meta']['asOf'];end=str(date.fromisoformat(day)+timedelta(days=1))
            paths=[('services','/api/platform/v2/services?limit=50','items',False),('telemetry','/api/platform/v2/telemetry?'+urlencode({'serviceId':'{service}','start':day,'end':end,'bucketMinutes':60},safe='{}'),'items',True)]
            if ui:paths=[('ui-'+name,'/api/platform/v2/services?view=baselib&limit=10' if name=='baselib' else '/api/platform/v2/views/'+name+'?limit=10','pages',False) for name in ['dashboard','baselib','profile','balance','dynamic','workorder']]
            if baseline:paths.insert(0,('bootstrap','/api/platform/bootstrap','pages',False))
            rows=[];cold=[]
            for name,path,shape,varied in paths:
                conn=http.client.HTTPConnection('127.0.0.1',port,timeout=60);status,body,elapsed,_=one(conn,path.replace('{service}',ids[0]),cookie);conn.close()
                if status!=200:raise RuntimeError(name+' warmup failed: '+str(status)+' '+body[:200].decode('utf-8','replace'))
                cold.append({'endpoint':name,'firstRequestMs':round(elapsed,3),'bytes':len(body),'note':'first call, not OS-cache-cold'})
                for concurrency in levels:
                    count=max(concurrency,16) if name=='bootstrap' else max(96,concurrency*3)
                    result={'endpoint':name,**load(port,path,concurrency,count,cookie,shape,ids if varied else None)};rows.append(result)
                    print(json.dumps({'case':case,**result}),flush=True)
            probe=mixed_probe(port,cookie,json.loads((seed/'pages/baselib.json').read_text(encoding='utf-8'))['data']['records'][0],case_out/'runtime.sqlite3') if mixed else None
            cpu_end=cpu_seconds();wall=time.perf_counter()-wall_start
            result={'case':case,'manifest':{key:manifest.get(key) for key in ['counts','databaseBytes','serviceCount']},'days':manifest['meta']['days'],'server':{'threads':16,'workers':1,'journalMode':'WAL' if wal else 'DELETE'},'firstRequests':cold,'http':rows,
                    'serverPeakRssMiB':round(max(rss,default=0)/1024**2,2),'serverCpuSeconds':round(cpu_end-cpu_start,3),'wallSeconds':round(wall,3),
                    'sqlWindow':sql_window(seed,ids[-1],day,end),'mixedWorkorderProbe':probe,'serverStartupSeconds':round(startup_seconds,3),'uiViews':ui}
            (case_out/'results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
            return result
        finally:
            stop.set()
            for child in monitor.children(recursive=True):
                try:child.terminate()
                except psutil.Error:pass
            process.terminate()
            try:process.wait(timeout=10)
            except subprocess.TimeoutExpired:process.kill();process.wait()
            memory_thread.join(timeout=2)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--datasets',type=Path,default=ROOT/'artifacts/performance/datasets');parser.add_argument('--output',type=Path,default=ROOT/'artifacts/performance/results');parser.add_argument('--days',nargs='+',type=int,default=[14,30,150]);parser.add_argument('--concurrency',nargs='+',type=int,default=[1,8,32]);parser.add_argument('--skip-bootstrap',action='store_true');parser.add_argument('--rollback-journal',action='store_true');parser.add_argument('--mixed-workorders',action='store_true',help='Probe real concurrent writes, conflict recovery and idempotency in the disposable runtime');parser.add_argument('--ui-views',action='store_true',help='Benchmark all six module APIs used by the migrated Vue UI');args=parser.parse_args()
    if any(not 1<=n<=64 for n in args.concurrency):parser.error('concurrency must be1..64')
    if args.output.exists():parser.error('Use a NEW results directory')
    args.output.mkdir(parents=True)
    report={'environment':{'python':sys.version.split()[0],'sqlite':sqlite3.sqlite_version,'logicalCpus':os.cpu_count(),'totalMemoryGiB':round(psutil.virtual_memory().total/1024**3,2),'platform':sys.platform},'limitations':['Single-machine loopback, client and server share CPU/OS cache.','Different response contracts: bootstrap returns six pages; v2 returns requested page/window. Not a like-for-like speedup.','Closed-loop throughput is not an open-loop saturation or production capacity claim.','AI external calls and production database migration are not load-tested.'],'cases':[]}
    for days in args.days:
        report['cases'].append(run_case((args.datasets/('days-'+str(days))).resolve(),args.output.resolve(),args.concurrency,not args.skip_bootstrap,not args.rollback_journal,args.mixed_workorders,args.ui_views))
        (args.output/'summary.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print('READY: '+str(args.output/'summary.json'),flush=True)
