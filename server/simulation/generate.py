#!/usr/bin/env python3
"""Generate an isolated six-page dataset. A NEW output directory is required."""
from __future__ import annotations
import argparse, calendar, csv, hashlib, json, math, os, shutil, sqlite3, tempfile
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
REGIONS=['晨曦分区','星河分区','远帆分区','流光分区']
LOAD_TYPES=['关键服务','弹性任务','常规服务']
USAGES=['在线推理','批量计算','数据处理','定时任务','通用服务']
USER_TYPES=['API服务','批处理','内部服务','边缘服务','Web服务','开发服务']
NODES=['A','B','C']
ORDER_STATES=['待派单','已分配','处理中','待反馈','待审核','已退回','已超时','已完成','已闭环']
SAMPLE_QUALITY=1.0

def file_sha256(path):
    digest=hashlib.sha256()
    with path.open('rb') as file:
        for chunk in iter(lambda:file.read(1024*1024),b''): digest.update(chunk)
    return digest.hexdigest()

def j(v): return json.dumps(v,ensure_ascii=False,separators=(',',':'),allow_nan=False)
def r(v): return round(float(v),6)
def write_json(p,v): p.write_text(json.dumps(v,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
def insert(c,t,v): c.execute(f'INSERT INTO {t} VALUES ({",".join("?" for _ in v)})',v)
def imbalance(v): return r((max(v)-min(v))/max(v)*100) if max(v)>1e-9 else 0.0

def risk(values):
    def longest(lo,hi=math.inf):
        n=peak=0
        for v in values:
            n=n+1 if lo<=v<hi else 0
            peak=max(peak,n)
        return peak/4
    if longest(30)>=1 or longest(25,30)>=2 or longest(20,25)>=4 or sum(v>=20 for v in values)/4>=6: return '严重'
    if longest(25,30)>=1 or longest(20,25)>=2: return '中度'
    return '轻度'

def gross_load(u,t):
    h=t.hour+t.minute/60
    p=u['simulationParameters']; g=p['group']
    if p['zeroLoad']: return 0.0
    if g%3==0: shape=1+.055*math.sin(h*.4+g)
    elif g%3==1:
        shape=.22+.82*math.exp(-((h-14)/4)**2)
        if u['usageCategory']=='定时任务': shape=.22+.82*math.exp(-((h-21)/3.5)**2)
    else: shape=.6+.24*math.sin((h-7)*math.pi/12)+.12*math.exp(-((h-20)/2.5)**2)
    day=1+.025*math.sin(t.toordinal()*.9+g)
    if t.weekday()>=5 and g%3==1: day*=.8
    return max(0,p['baseCpu']*shape*(1+.12*math.cos((t.month-7)*math.pi/6))*day)

def queued_cpu(u,t):
    # Batch admission queue: a bounded fraction of demand, never negative usage.
    return gross_load(u,t)*(.15 if 8<=t.hour<18 else .05) if u['isBatch'] else 0.0


def node_weights(u,t):
    if u['placementMode']=='单节点':return [float(p==u['simulatedNode']) for p in NODES]
    weights=[.28,.33,.39]
    scenario=u['simulationParameters']['clusterIndex']%3
    if 10<=t.hour+t.minute/60<11.5:
        factors=[1.65,1,.75] if scenario==1 else [3,1,.3] if scenario==2 else [1,1,1]
        weights=[w*f for w,f in zip(weights,factors)]
    return [w/sum(weights) for w in weights]


def latency(si,t,p):
    # Independent synthetic request latency, in milliseconds.
    base=18+si%7*3+2*math.sin(t.hour*math.pi/12)+[0,1.5,3][p]
    return base+140 if si%11==0 and 19<=t.hour+t.minute/60<19.5 else base


def feature(v):
    avg=sum(v)/len(v); peak=max(v); valley=min(v)
    cv=math.sqrt(sum((x-avg)**2 for x in v)/len(v))/avg if avg else 0
    k=v.index(peak)
    return {'avg':r(avg),'max':r(peak),'min':r(valley),'cv':r(cv),'peakHour':k//4,'peakTime':f'{k//4:02}:{k%4*15:02}',
            'stability':'较稳定' if cv<.18 else '中等波动' if cv<.4 else '波动明显',
            'loadFactor':r(avg/peak) if peak else 0,'valleyRatio':r((peak-valley)/peak) if peak else 0,'cpuHours':r(sum(v)*.25)}

def identify(u,f):
    if f['max']==0: return '常规服务'
    if u['continuityRequired'] and f['cv']<.18: return '关键服务'
    if u['adjustable'] and f['valleyRatio']>=.25: return '弹性任务'
    return '常规服务'

def build(args,out):
    end=date.fromisoformat(args.as_of); start=end-timedelta(days=args.days-1)
    c=sqlite3.connect(out/'simulation.sqlite3')
    c.executescript(Path(__file__).with_name('schema.sql').read_text(encoding='utf-8-sig'))
    meta={'schemaVersion':'3.0','seed':args.seed,'asOf':args.as_of,'startDate':start.isoformat(),'days':args.days,
          'intervalMinutes':15,'timezone':'Asia/Shanghai','simulationOnly':True,
          'units':{'load':'vCPU','resource':'vCPU·h','capacity':'vCPU','latency':'ms','utilization':'%'},
          'telemetryDefinition':'CPU demand minus queued demand; node utilization uses configured vCPU capacity',
          'syntheticData':True,'forecastModels':['previous_day','previous_week'],
          'forecastDisclaimer':'causal baselines, not trained DailyBaseline/WeeklyBaseline',
          'missingNodePolicy':'UNKNOWN is never silently converted to A/B/C','profileConfidence':None}
    for k,v in meta.items(): insert(c,'metadata',(k,j(v)))
    centers=[]; pools=[]; clusters=[]; services=[]; staff=[]; profiles=[]; alarms=[]; orders=[]
    for i,region in enumerate(REGIONS):
        office={'id':f'OC-{i+1:02}','name':f'{region}演示运维中心','domain':'演示域','campus':'星云资源园区','zone':region}
        centers.append(office); insert(c,'centers',(office['id'],office['name'],region,j(office)))
        for n in range(2):
            line={'id':f'RP-{i*2+n+1:02}','centerId':office['id'],'name':f'{region}演示资源池{n+1}','networkTier':10}
            pools.append(line); insert(c,'pools',(line['id'],office['id'],line['name'],j(line)))
            w={'id':f'WK-{i*2+n+1:02}','centerId':office['id'],'name':f'{region}演示实施员{n+1}'}
            staff.append(w); insert(c,'workers',(w['id'],office['id'],j(w)))
    for i in range(args.clusters):
        line=pools[i%8]; office=centers[(i%8)//2]; total_cpu=[192,240,288,336,384,432][i%6]
        s={'id':f'CL-{i+1:03}','poolId':line['id'],'centerId':office['id'],'name':f'{office["zone"]}演示集群-{i+1:03}',
           'domain':'演示域','campus':'星云资源园区','region':office['zone'],'zone':office['zone'],
           'category':['在线业务','数据服务','批处理业务','边缘业务'][i%4],'clusterType':'共享集群' if i%3 else '专用集群','totalCapacityCpu':total_cpu,'nodeCapacityCpu':[r(total_cpu*w) for w in [.28,.33,.39]],
           'layoutX':i%6,'layoutY':i//6,'locationSource':'synthetic topology layout','index':i}
        clusters.append(s); insert(c,'clusters',(s['id'],line['id'],s['name'],total_cpu,j(s)))
        for n in range(args.services_per_cluster):
            ix=i*args.services_per_cluster+n; group=n//3; single=n<9
            physical=NODES[n%3] if single else 'ABC'
            original=physical if single else 'NA'; verified=original; status=['已校核','待校核','校核异常'][ix%3]
            if ix%13==0: original,verified,status='UNKNOWN','UNKNOWN','待校核'
            elif single and ix%11==0: original=NODES[(n+1)%3]; status='已校核'
            elif status!='已校核': verified='UNKNOWN'
            u={'id':f'SV-{ix+1:06}','serviceId':f'SIM{ix+1:08}','serviceName':f'演示服务{ix+1:04}',
               'clusterId':s['id'],'clusterName':s['name'],'region':office['zone'],'domain':'演示域','campus':'星云资源园区','zone':office['zone'],
               'centerId':office['id'],'managementUnit':office['name'],'poolId':line['id'],'poolName':line['name'],
               'assetId':f'DEMO-ASSET-{ix+1:08}','measurementPoint':'1','address':f'{office["zone"]}模拟地址{ix+1}号（非真实地址）',
               'placementMode':'单节点' if single else '多节点分片' if n%2==0 else '多节点副本',
               'originalNode':original,'verifiedNode':verified,'simulatedNode':physical,'checkStatus':status,
               'source':'统一仿真生成器V2','serviceType':USER_TYPES[ix%6],'usageCategory':USAGES[group%5],
               'controlled':bool(group%2),'adjustable':group%3==1,'continuityRequired':group%3==0,
               'isBatch':group%5==0 and i%4==3,'batchQuotaCpu':24 if group%5==0 and i%4==3 else 0,
               'autoscalingEnabled':ix%4!=0,'isReplicated':not single,'createdAt':f'{(end-timedelta(days=(ix//3*3)%400+14)).isoformat()} 08:00:00',
               'updatedAt':f'{args.as_of} 17:00:00','history':[],
               'simulationParameters':{'baseCpu':(7+i%5+group*.8+(args.seed%17)*.03)*(s['nodeCapacityCpu'][n%3]/(total_cpu/3) if single else 1),'group':group,'clusterIndex':i,'zeroLoad':i==0 and group==0}}
            if status=='已校核':
                u['history'].append({'time':f'{args.as_of} 08:00:00','type':'节点归属校核','actor':'演示校核员',
                                    'changes':[{'field':'校核后节点归属','before':original,'after':verified}],'remark':'核对模拟物理部署后确认'})
            services.append(u); insert(c,'services',(u['id'],s['id'],u['assetId'],u['placementMode'],original,verified,j(u)))
            if u['history']:
                h=u['history'][0]; insert(c,'node_history',(f'PH-{ix+1:06}',u['id'],h['time'],j(h)))
    latest={}; cluster_series=defaultdict(list); line_totals=defaultdict(lambda:[0.0]*6)
    for s in clusters:
        members=[u for u in services if u['clusterId']==s['id']]; latest[s['id']]={}; totals=[[0.0]*6 for _ in range(args.days*96)]
        for u in members:
            batch=[]; last=[]
            for step in range(args.days*96):
                t=datetime.combine(start,datetime.min.time())+timedelta(minutes=step*15); ts=t.isoformat(sep=' ')
                gross,gen=r(gross_load(u,t)),r(queued_cpu(u,t)); net=r(gross-gen)
                node=[r(net*w) for w in node_weights(u,t)]; node[2]=r(net-node[0]-node[1])
                node_latencies=[r(latency(s['index'],t,p)) for p in range(3)]; node_utilizations=[r(node[p]/s['nodeCapacityCpu'][p]*100) for p in range(3)]
                batch.append((u['id'],ts,gross,gen,net,*node,*node_latencies,*node_utilizations,SAMPLE_QUALITY,'synthetic_complete'))
                for p,v in enumerate([gross,gen,net,*node]): totals[step][p]+=v
                if step>=(args.days-1)*96: last.append({'time':ts,'requestedCpu':gross,'queuedCpu':gen,'usedCpu':net,'nodeCpu':node,'latency':node_latencies,'utilization':node_utilizations})
            c.executemany('INSERT INTO service_samples VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',batch); latest[s['id']][u['id']]=last
        batch=[]
        for step,values in enumerate(totals):
            t=datetime.combine(start,datetime.min.time())+timedelta(minutes=step*15); ts=t.isoformat(sep=' '); values=[r(v) for v in values]
            node_latencies=[r(latency(s['index'],t,p)) for p in range(3)]; node_utilizations=[r(values[p+3]/s['nodeCapacityCpu'][p]*100) for p in range(3)]
            rate=max(abs(v)/cap*100 for v,cap in zip(values[3:],s['nodeCapacityCpu']))
            record=(s['id'],ts,*values,*node_latencies,*node_utilizations,r(rate),imbalance(node_utilizations),imbalance(node_latencies)); batch.append(record)
            for p,v in enumerate(values): line_totals[(s['poolId'],ts)][p]+=v
            if step>=(args.days-1)*96: cluster_series[s['id']].append(record)
        c.executemany('INSERT INTO cluster_samples VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',batch)
        print(f'generated {s["id"]}: {len(members)} services / {len(batch)} timestamps',flush=True)
    c.executemany('INSERT INTO pool_samples VALUES (?,?,?,?,?,?,?,?)',[(lid,ts,*[r(v) for v in vls]) for (lid,ts),vls in sorted(line_totals.items())])
    for ix,u in enumerate(services):
        samples=latest[u['clusterId']][u['id']]; f=feature([s['requestedCpu'] for s in samples]); original=identify(u,f)
        current=LOAD_TYPES[(LOAD_TYPES.index(original)+1)%3] if ix%7==2 else original
        status='已修正' if current!=original else '已确认' if ix%4==0 else '待校验'
        facts=[f'平均{f["avg"]}vCPU，最大{f["max"]}vCPU，最小{f["min"]}vCPU。',
               f'CV={r(f["cv"]*100)}%，峰谷差率{r(f["valleyRatio"]*100)}%，峰值时刻{f["peakTime"]}。',
               f'连续运行演示属性={u["continuityRequired"]}，可调演示属性={u["adjustable"]}。',
               '零资源负载不作敏感性判断；连续运行且CV<18%为敏感，可调且峰谷差率≥25%为可调，其余为一般。']
        history=[]
        if status!='待校验':
            h={'time':f'{(end+timedelta(days=1)).isoformat()} 00:05:00','before':original,'after':current,'original':original,'status':status,'actor':'演示画像校验员',
               'notes':'核对模拟属性后人工修正' if status=='已修正' else '核对模拟曲线后确认原分类'}
            history.append(h); insert(c,'profile_history',(f'CL-{ix+1:06}',u['id'],h['time'],j(h)))
        profile={'id':u['id'],'serviceId':u['serviceId'],'serviceName':u['serviceName'],'clusterId':u['clusterId'],'originalType':original,'currentType':current,
                 'confidence':None,'confidenceSource':'demonstration rules, not calibrated probability','features':f,'basis':facts,
                 'generatedAt':f'{(end+timedelta(days=1)).isoformat()} 00:00:00','updatedAt':history[-1]['time'] if history else f'{(end+timedelta(days=1)).isoformat()} 00:00:00','checkStatus':status,'history':history,
                 'checkedAt':history[-1]['time'] if history else '', 'reviewer':history[-1]['actor'] if history else '',
                 'reviewNotes':history[-1]['notes'] if history else '', 'series96':[s['requestedCpu'] for s in samples],
                 'series24':[r(sum(s['requestedCpu'] for s in samples[h*4:h*4+4])/4) for h in range(24)]}
        profiles.append(profile); insert(c,'service_profiles',(u['id'],original,current,status,j(profile)))
        for season,month in [('spring',4),('summer',7),('autumn',10),('winter',1)]:
            for hour in range(24): insert(c,'seasonal_profiles',(u['id'],season,hour,r(gross_load(u,datetime(end.year,month,15,hour))),'modeled_typical_day'))
        for offset in range(12):
            serial=end.year*12+end.month-1-offset; year,m0=divmod(serial,12); month=m0+1
            vals=[gross_load(u,datetime(year,month,15,h)) for h in range(24)]
            insert(c,'monthly_features',(u['id'],f'{year}-{month:02}',r(sum(vals)*calendar.monthrange(year,month)[1]),r(sum(vals)/24),r(max(vals)),'modeled_month_from_typical_day_not_full_observation'))
    for i,s in enumerate(clusters):
        samples=cluster_series[s['id']]; grade=risk([v[-2] for v in samples]); state=['待确认','处理中','待回访','待关闭','已关闭'][i%5]
        stages=['告警生成']+(['告警确认'] if state!='待确认' else [])+(['完成处置，待回访'] if state in ['待回访','待关闭','已关闭'] else [])+(['回访完成，待关闭'] if state in ['待关闭','已关闭'] else [])+(['告警关闭'] if state=='已关闭' else [])
        alarm={'id':f'AL-{i+1:04}','clusterId':s['id'],'clusterName':s['name'],'region':s['region'],'risk':grade,
               'riskLevel':{'轻度':'low','中度':'medium','严重':'high'}[grade],'status':state,
               'maxUtilizationSkew':max(v[-2] for v in samples),'maxLatencySkew':max(v[-1] for v in samples),
               'maxLoadRate':max(v[-3] for v in samples),'maxLatency':max(max(v[8:11]) for v in samples),
               'type':'集群资源超配' if max(v[-3] for v in samples)>100 else '响应超时' if max(max(v[8:11]) for v in samples)>120 else '三节点负载偏斜',
               'isObservationOnly':grade=='轻度','triggerTime':f'{args.as_of} 10:00:00','owner':'未分配' if state=='待确认' else staff[i%8]['name'],
               'history':[{'time':f'{args.as_of} {8+n:02}:00:00','actor':'演示运维员','result':name} for n,name in enumerate(stages)]}
        def triggered(v):
            return v[-3]>100 if alarm['type']=='集群资源超配' else max(v[8:11])>120 if alarm['type']=='响应超时' else v[-2]>=20
        triggering=next((v for v in samples if triggered(v)),samples[0])
        trigger=datetime.fromisoformat(triggering[1]); alarm['triggerTime']=trigger.isoformat(sep=' ')
        alarm['history']=[{'time':(trigger+timedelta(minutes=n*15)).isoformat(sep=' '),'actor':'演示运维员','result':name} for n,name in enumerate(stages)]
        alarm['maintenance']=None; alarm['followup']=None; alarm['closure']=None
        if state in ['待回访','待关闭','已关闭']:
            alarm['maintenance']={'method':'模拟资源负载调整','owner':alarm['owner'],'start':(trigger+timedelta(minutes=20)).isoformat(sep=' '),
              'end':(trigger+timedelta(minutes=30)).isoformat(sep=' '),'description':'演示运维核查和资源负载转移','result':'已解决','needVisit':'是','submitted':True}
        if state in ['待关闭','已关闭']:
            alarm['followup']={'target':'演示关联服务','time':(trigger+timedelta(minutes=45)).isoformat(sep=' '),'method':'模拟电话回访',
              'feedback':'演示问题已解决','solved':'是','advice':'继续观察','submitted':True}
        if state=='已关闭': alarm['closure']={'reason':'演示处置及回访均完成','confirmed':True,'time':(trigger+timedelta(minutes=60)).isoformat(sep=' ')}
        alarm['eligible']=state=='待关闭'
        alarms.append(alarm); insert(c,'alarms',(alarm['id'],s['id'],grade,state,j(alarm)))
    cluster_by_id={s['id']:s for s in clusters}
    for i in range(max(72,args.clusters*3)):
        business=['部署','扩容','迁移','下线'][i%4]
        pool=services if business=='部署' else [u for u in services if next(p for p in profiles if p['id']==u['id'])['features']['max']>0]
        u=pool[(i*7)%len(pool)]; s=cluster_by_id[u['clusterId']]; state=ORDER_STATES[i%9]
        source_cluster=None
        if business=='迁移':
            source_cluster=s['id']; s=clusters[(clusters.index(s)+1)%len(clusters)]
        if business in ['迁移','下线'] and state in ['已完成','已闭环','待审核','已退回']: state='待反馈'
        worker=next(w for w in staff if w['centerId']==s['centerId']) if state!='待派单' else None
        created=datetime.combine(end-timedelta(days=i%7+1),datetime.min.time())+timedelta(hours=8)
        stages=['工单生成']+(['工单分配'] if worker else [])+(['运维处理中'] if state not in ['待派单','已分配'] else [])
        if state in ['待审核','已退回','已完成','已闭环']: stages+=['提交运维反馈']
        if state in ['已完成','已闭环']: stages+=['审核通过','工单完成']
        elif state=='已退回': stages+=['审核退回，待修改']
        elif state=='已超时': stages+=['超过计划期限，待处理']
        records=[{'time':(created+timedelta(minutes=k*35)).isoformat(sep=' '),'actor':worker['name'] if worker else '演示调度员','content':name,'result':name} for k,name in enumerate(stages)]
        actual=u['simulatedNode'] if state in ['待审核','已退回','已完成','已闭环'] else None
        deadline=created+timedelta(hours=24) if state in ['已超时','已完成','已闭环'] else datetime.combine(end+timedelta(days=1),datetime.min.time())+timedelta(hours=18)
        existing=next(p for p in profiles if p['id']==u['id'])['features']['max']
        estimated=r(min(3+i%12,existing)) if business in ['迁移','下线'] else r(3+i%12)
        order={'id':f'WO-{i+1:05}','serviceKey':u['id'],'serviceId':u['serviceId'],'serviceName':u['serviceName'],'clusterId':s['id'],'cluster':s['name'],
               'workerId':worker['id'] if worker else None,'worker':worker['name'] if worker else '',
               'alarmId':next(a['id'] for a in alarms if a['clusterId']==s['id']),'businessType':business,'type':'资源变更接入','placement':u['placementMode'],
               'originalNode':u['originalNode'],'actualNode':actual,'status':state,'estimatedLoad':estimated,'existingLoadCpu':existing,'requestedLoadCpu':r(existing+estimated) if business=='扩容' else estimated,'netDeltaCpu':-estimated if business=='下线' else estimated,'sourceClusterId':source_cluster,'level':['低','中','高'][i%3],
               'createdAt':created.isoformat(sep=' '),'deadline':deadline.isoformat(sep=' '),'address':u['address'],'records':records,
               'recommendation':None,'attachments':[],'source':'demo-v1'}
        insert(c,'work_orders',(order['id'],u['id'],s['id'],order['workerId'],order['alarmId'],business,state,j(order)))
        for k,h in enumerate(records): insert(c,'work_order_history',(f'{order["id"]}-H{k+1}',order['id'],h['time'],j(h)))
        if business in ['部署','扩容'] and u['placementMode']=='单节点' and i%8!=0 and (business=='部署' or u['verifiedNode'] in NODES):
            peak=max(cluster_series[s['id']],key=lambda v:v[4]); before=list(peak[5:8]); plans=[]
            existing_at_peak=next(v['usedCpu'] for v in latest[s['id']][u['id']] if v['time']==peak[1])
            for p,node in enumerate(NODES):
                after=before[:]
                if business=='扩容': after[NODES.index(u['verifiedNode'])]-=existing_at_peak
                after[p]+=order['estimatedLoad']+(existing_at_peak if business=='扩容' else 0)
                rates=[r(abs(v)/cap*100) for v,cap in zip(after,s['nodeCapacityCpu'])]
                unb=imbalance(rates); score=r(unb+max(0,max(rates)-100)*2)
                plans.append({'node':node,'beforeNodeCpu':before,'afterNodeCpu':[r(v) for v in after],'nodeRates':rates,'score':score,
                              'feasible':max(rates)<=100,'reason':f'{node}相新增{order["estimatedLoad"]}vCPU后最大负载率{max(rates):.2f}%，负载偏斜度{unb:.2f}%；容量可行优先，再按负载偏斜度评分排序。'})
            plans.sort(key=lambda p:(not p['feasible'],p['score'],p['node']))
            for rank,plan in enumerate(plans,1):
                plan['rank']=rank; insert(c,'node_candidates',(order['id'],plan['node'],rank,j(plan)))
            order['recommendation']={'node':plans[0]['node'] if plans[0]['feasible'] else None,'feasible':plans[0]['feasible'],
                                     'reason':plans[0]['reason'] if plans[0]['feasible'] else '三节点方案均超容量，不生成可执行接入结论。','candidates':plans}
        latest_peak=max(cluster_series[s['id']],key=lambda v:v[4])
        order['loads']=list(latest_peak[5:8]); order['loadRates']=[r(abs(v)/cap*100) for v,cap in zip(order['loads'],s['nodeCapacityCpu'])]
        order['feedback']=None
        if actual:
            prof=next(p for p in profiles if p['id']==u['id'])
            order['feedback']={'node':actual,'artifactState':'已安装','loadType':prof['currentType'],'load':max(.1,prof['features']['max']),'controlled':'是' if u['controlled'] else '否','adjustable':'是' if u['adjustable'] else '否','worker':worker['name'],'time':records[3]['time'],'notes':'演示运维反馈，非真实实施记录','result':'正常','reason':''}
        if order['recommendation']:
            order['recommendation']['predicted']=order['recommendation']['candidates'][0]['afterNodeCpu'] if order['recommendation']['feasible'] else None
        if i%6==0:
            att={'id':f'ATT-{i+1:05}','name':f'{order["id"]}-演示实施说明.txt','type':'text/plain','source':'generated_demo_document',
                 'path':f'attachments/{order["id"]}.txt','uploaded':False}
            (out/'attachments').mkdir(exist_ok=True); (out/att['path']).write_text('仿真说明，非运维照片、非真实上传。\n'+order['id'],encoding='utf-8')
            order['attachments'].append(att); insert(c,'attachments',(att['id'],order['id'],j(att)))
        c.execute('UPDATE work_orders SET payload=? WHERE id=?',(j(order),order['id'])); orders.append(order)
    origin=datetime.combine(end-timedelta(days=1),datetime.min.time())+timedelta(hours=23,minutes=45)
    for s in clusters:
        for model,lag in [('previous_day',1),('previous_week',7)]:
            for h in range(24):
                target=datetime.combine(end,datetime.min.time())+timedelta(hours=h,minutes=45); past=target-timedelta(days=lag)
                actual=c.execute('SELECT cpu_used FROM cluster_samples WHERE cluster_id=? AND time=?',(s['id'],target.isoformat(sep=' '))).fetchone()[0]
                predicted=c.execute('SELECT cpu_used FROM cluster_samples WHERE cluster_id=? AND time=?',(s['id'],past.isoformat(sep=' '))).fetchone()[0]
                insert(c,'forecast_backtests',(s['id'],model,origin.isoformat(sep=' '),target.isoformat(sep=' '),int((target-origin).total_seconds()/900),actual,predicted,r(predicted-actual)))
    cases=[('unknown_node','remain UNKNOWN, never infer A/B/C',{'originalNode':'UNKNOWN','verifiedNode':'UNKNOWN'}),
           ('three_node_na','NA is not missing',{'placementMode':'多节点副本','originalNode':'NA','verifiedNode':'NA'}),
           ('duplicate_user','reject duplicate ID',{'serviceId':services[0]['serviceId']}),
           ('node_conflict','reject or flag incompatible node',{'placementMode':'多节点分片','verifiedNode':'A'}),
           ('missing_sample','show incomplete state; never replace null with zero',{'utilization':[1,None,3]}),
           ('zero_mape','exclude zero denominators',{'actual':[0,0,0],'predicted':[0,1,0]}),
           ('queued_demand','queued demand is bounded by request',{'requestedCpu':6,'queuedCpu':2,'usedCpu':4}),
           ('no_feasible_node','no executable recommendation if all overloaded',{'nodeCpu':[110,110,110],'nodeCapacityCpu':[100,100,100],'addedCpu':5})]
    for ident,expectation,payload in cases: insert(c,'quality_cases',(ident,expectation,j(payload)))
    for worker in staff:
        assigned=[o for o in orders if o['workerId']==worker['id']]
        completed=[o for o in assigned if o['status'] in ['已完成','已闭环']]
        worker['active']=sum(o['status'] not in ['已完成','已闭环'] for o in assigned)
        worker['closed']=len(completed)
        worker['rate']=r(sum(o['records'][-1]['time']<=o['deadline'] for o in completed)/len(completed)*100) if completed else None
        worker['score']=None
        c.execute('UPDATE workers SET payload=? WHERE id=?',(j(worker),worker['id']))
    c.commit()
    export_all(c,out,meta,centers,pools,clusters,services,profiles,alarms,orders,staff,latest,cluster_series)
    c.execute('ANALYZE'); c.commit(); c.close()


def export_all(c,out,meta,centers,pools,clusters,services,profiles,alarms,orders,staff,latest,cluster_series):
    pages=out/'pages'; pages.mkdir()
    by_id={p['id']:p for p in profiles}
    statuses=[{'name':s,'value':sum(o['status']==s for o in orders)} for s in ORDER_STATES]
    dashboard={'summary':{'centers':len(centers),'clusters':len(clusters),'services':len(services),'orders':len(orders)},
               'risk':dict(Counter(a['riskLevel'] for a in alarms)),'serviceTypes':dict(Counter(u['serviceType'] for u in services)),
               'usageCategories':dict(Counter(u['usageCategory'] for u in services)),'loadTypes':dict(Counter(p['currentType'] for p in profiles)),
               'clusterTypes':dict(Counter(s['clusterType'] for s in clusters)),'workorderStatuses':statuses,
               'regions':[{'name':d,'clusters':sum(s['region']==d for s in clusters),'services':sum(u['region']==d for u in services)} for d in REGIONS],
               'trend7Days':[{'date':(date.fromisoformat(meta['asOf'])-timedelta(days=k)).isoformat(),
                              'createdOrders':sum(o['createdAt'][:10]==(date.fromisoformat(meta['asOf'])-timedelta(days=k)).isoformat() for o in orders),
                              'completedOrders':sum(o['status'] in ['已完成','已闭环'] and o['records'][-1]['time'][:10]==(date.fromisoformat(meta['asOf'])-timedelta(days=k)).isoformat() for o in orders)} for k in reversed(range(7))]}
    portraits=[]
    for u in services:
        p=by_id[u['id']]; seasons=defaultdict(list)
        for season,cpu in c.execute('SELECT season,requested_cpu FROM seasonal_profiles WHERE service_id=? ORDER BY season,hour',(u['id'],)): seasons[season].append(cpu)
        months=[dict(zip(['month','cpuHours','avgCpu','peakCpu','source'],row)) for row in c.execute('SELECT month,cpu_hours,avg_cpu,peak_cpu,source FROM monthly_features WHERE service_id=? ORDER BY month',(u['id'],))]
        portraits.append({**u,**p,'series':p['series24'],'seasons':dict(seasons),'monthly':months,'months':[v['cpuHours'] for v in months]})
    balance=[]
    for a in alarms:
        s=next(s for s in clusters if s['id']==a['clusterId']); samples=[{'time':v[1],'nodes':list(v[11:14]),'balance':v[-2]} for v in cluster_series[s['id']]]
        balance.append({**s,**a,'id':s['id'],'alarmId':a['id'],'kind':'cluster','clusterName':s['name'],'samples':samples,
                          'first':samples[0]['time'],'last':samples[-1]['time'],'duration':sum(v['balance']>=20 for v in samples)*.25,
                          'maintenance':a.get('maintenance'),'followup':a.get('followup'),'closure':a.get('closure'),'eligible':a.get('eligible',False)})
    for line in pools:
        members=[s for s in clusters if s['poolId']==line['id']]; values=list(c.execute('SELECT * FROM pool_samples WHERE pool_id=? AND time>=? ORDER BY time',(line['id'],meta['asOf'])))
        capacities=[sum(s['nodeCapacityCpu'][p] for s in members) for p in range(3)]
        samples=[{'time':v[1],'nodes':[r(x/capacities[p]*100) for p,x in enumerate(v[5:8])],'balance':imbalance([x/capacities[p]*100 for p,x in enumerate(v[5:8])])} for v in values]
        balance.append({'id':line['id'],'kind':'pool','poolId':line['id'],'poolName':line['name'],'clusterName':f'{len(members)}个集群汇总',
                          'members':[s['name'] for s in members],'domain':'演示域','campus':'星云资源园区','region':members[0]['region'],
                          'risk':risk([v['balance'] for v in samples]),'status':'待确认','samples':samples,'alarmId':f'AL-LINE-{line["id"]}',
                          'first':samples[0]['time'],'last':samples[-1]['time']})
    hourly=[]
    for s in clusters:
        data=cluster_series[s['id']]
        hourly.append({'clusterId':s['id'],'clusterName':s['name'],'capacity':s['nodeCapacityCpu'],
                       'hours':[{'time':data[h*4][1],'requestedCpu':r(sum(v[2] for v in data[h*4:h*4+4])/4),'queuedCpu':r(sum(v[3] for v in data[h*4:h*4+4])/4),'usedCpu':r(sum(v[4] for v in data[h*4:h*4+4])/4),
                                 'nodeCpu':[r(sum(v[p+5] for v in data[h*4:h*4+4])/4) for p in range(3)]} for h in range(24)]})
    backtests=[dict(zip(['clusterId','model','origin','target','leadSteps','actualCpu','predictedCpu','errorCpu'],v)) for v in c.execute('SELECT * FROM forecast_backtests')]
    metrics=[]
    for sid in [s['id'] for s in clusters]:
        for model in ['previous_day','previous_week']:
            vals=[v for v in backtests if v['clusterId']==sid and v['model']==model]
            errs=[v['predictedCpu']-v['actualCpu'] for v in vals]
            nonzero=[v for v in vals if abs(v['actualCpu'])>.001]
            metrics.append({'clusterId':sid,'model':model,'samples':len(vals),'mae':r(sum(abs(v) for v in errs)/len(errs)),
              'rmse':r(math.sqrt(sum(v*v for v in errs)/len(errs))),
              'mape':r(sum(abs((v['predictedCpu']-v['actualCpu'])/v['actualCpu']) for v in nonzero)/len(nonzero)*100) if nonzero else None,
              'mapeSamples':len(nonzero)})
    future=[]
    next_day=date.fromisoformat(meta['asOf'])+timedelta(days=1)
    for s in clusters:
        last=cluster_series[s['id']]
        future.append({'clusterId':s['id'],'model':'previous_day','origin':last[-1][1],
          'points':[{'time':(datetime.combine(next_day,datetime.min.time())+timedelta(hours=h,minutes=45)).isoformat(sep=' '),
            'predictedNodeCpu':list(last[h*4+3][5:8]),'predictedCpu':last[h*4+3][4],'actualCpu':None,
            'predictedLatency':list(last[h*4+3][8:11]),'predictedUtilization':list(last[h*4+3][11:14])} for h in range(24)]})
    payloads={'dashboard':dashboard,'baselib':{'records':services,'clusters':clusters,'pools':pools,'centers':centers},
              'balance':{'records':balance,'alarms':alarms},'dynamic':{'clusters':clusters,'pools':pools,'services':services,'hourly':hourly,'backtests':backtests,'metrics':metrics,'futureForecasts':future,
              'nodeCandidates':[{'orderId':oid,**json.loads(v)} for oid,v in c.execute('SELECT order_id,payload FROM node_candidates')]},
              'profile':{'records':portraits},'workorder':{'orders':orders,'workers':staff,'statusDist':statuses,'summary':[{'label':'工单总数','value':len(orders)}],'trend':{'labels':[d['date'][5:] for d in dashboard['trend7Days']],'unit':'单','series':[{'name':'新增','data':[d['createdOrders'] for d in dashboard['trend7Days']],'color':'#00bfff'},{'name':'闭环','data':[d['completedOrders'] for d in dashboard['trend7Days']],'color':'#2ee6a8'}]}}}
    for page,payload in payloads.items(): write_json(pages/f'{page}.json',{'meta':meta,'data':payload})
    with (out/'users_node_import.csv').open('w',encoding='utf-8-sig',newline='') as file:
        writer=csv.writer(file); writer.writerow(['服务编号','服务名称','所属区域','集群名称','部署类型','原始接入节点归属','校核后节点归属','数据来源','校核状态'])
        label={'UNKNOWN':'未识别','NA':'不适用','A':'A节点','B':'B节点','C':'C节点'}
        for u in services: writer.writerow([u['serviceId'],u['serviceName'],u['region'],u['clusterName'],u['placementMode'],label[u['originalNode']],label[u['verifiedNode']],u['source'],u['checkStatus']])
    with (out/'profile_features.csv').open('w',encoding='utf-8-sig',newline='') as file:
        writer=csv.writer(file); writer.writerow(['服务编号','所属集群','原始分类','当前分类','平均资源负载vCPU','峰值vCPU','谷值vCPU','波动系数','日资源使用量vCPU·h','校验状态'])
        for u,p in zip(services,profiles):
            f=p['features']; writer.writerow([u['serviceId'],u['clusterName'],p['originalType'],p['currentType'],f['avg'],f['max'],f['min'],f['cv'],f['cpuHours'],p['checkStatus']])
    counts={v[0]:c.execute(f'SELECT count(*) FROM {v[0]}').fetchone()[0] for v in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    write_json(out/'manifest.json',{'meta':meta,'counts':counts,'coverage':{'riskLevels':dict(Counter(a['risk'] for a in alarms)),
               'workorderStates':dict(Counter(o['status'] for o in orders)),'loadTypes':dict(Counter(p['currentType'] for p in profiles)),
               'nodeStatuses':dict(Counter(u['checkStatus'] for u in services))},'syntheticOnly':True,
               'notice':'Isolated V2 data; all identities and telemetry are independently synthesized.'})

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,default=ROOT/'data'/'public_demo_v3'); p.add_argument('--as-of',default='2025-01-18')
    p.add_argument('--clusters',type=int,default=24); p.add_argument('--services-per-cluster',type=int,default=15)
    p.add_argument('--days',type=int,default=14); p.add_argument('--seed',type=int,default=424242); args=p.parse_args()
    if args.clusters<8 or args.clusters%8 or args.services_per_cluster<12 or args.services_per_cluster%3 or args.days<8:
        p.error('clusters: multiple of 8; services-per-cluster: multiple of 3 >=12; days >=8')
    date.fromisoformat(args.as_of); target=args.output.resolve()
    if target.exists(): p.error(f'output exists; choose a NEW directory, nothing overwritten: {target}')
    target.parent.mkdir(parents=True,exist_ok=True); temp=Path(tempfile.mkdtemp(prefix='.simulation-build-',dir=target.parent))
    try:
        build(args,temp)
        from validate import validate
        report=validate(temp); write_json(temp/'validation.json',report)
        if not report['passed']: raise ValueError('validation failed: '+j(report['errors']))
        hashes={str(f.relative_to(temp)).replace('\\','/'):file_sha256(f) for f in sorted(temp.rglob('*')) if f.is_file()}
        write_json(temp/'checksums.json',hashes); os.replace(temp,target); print('READY: '+str(target),flush=True)
    finally:
        if temp.exists(): shutil.rmtree(temp)
if __name__=='__main__': main()
