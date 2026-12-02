"""Causal baseline prediction using stored telemetry; no trained model is claimed."""
from datetime import datetime,timedelta
import math,json,uuid
from . import runtime as rt
P=['A','B','C'];MODELS={'previous_day':('前一日同刻基线',1),'previous_week':('前一周同刻基线',7)}
def date(v):
    try:return datetime.fromisoformat(str(v).replace('T',' ').replace('Z',''))
    except (ValueError,TypeError):raise rt.BusinessError('时间格式无效')
def ms(t):return int(t.replace(tzinfo=rt.timezone(rt.timedelta(hours=8))).timestamp()*1000)
def rounded(v):return round(v,3)
def metrics(a,p):
    pairs=[(x,y) for x,y in zip(a,p) if x is not None and y is not None];n=len(pairs);valid=[(x,y) for x,y in pairs if abs(x)>.001]
    return {'mae':rounded(sum(abs(y-x) for x,y in pairs)/n) if n else None,'rmse':rounded(math.sqrt(sum((y-x)**2 for x,y in pairs)/n)) if n else None,'mape':rounded(sum(abs((y-x)/x) for x,y in valid)/len(valid)*100) if valid else None,'samples':n,'mapeSamples':len(valid)}
def cluster(c,ident):
    s=next((s for s in rt.payloads(c,'clusters') if s['id']==ident),None)
    if not s:raise rt.BusinessError('集群不存在')
    return {**s,'area':s['region'],'clusterId':s['id'],'capacity':s['nodeCapacityCpu']}
def resolve(c,o):
    if not isinstance(o,dict):raise rt.BusinessError('请选择预测对象')
    kind=o.get('kind');ident=o.get('id')
    if kind in ['cluster','service','pool','order']:
        if kind=='order':
            row=c.execute('SELECT service_id FROM work_orders WHERE id=?',(ident,)).fetchone()
            if not row:raise rt.BusinessError('工单不存在')
            user=rt.user_by_id(c,row[0]);return [('service',user['id'])]
        table={'cluster':'clusters','service':'services','pool':'pools'}[kind]
        if not c.execute('SELECT 1 FROM '+table+' WHERE id=?',(ident,)).fetchone():raise rt.BusinessError('预测对象不存在')
        return [(kind,ident)]
    members=rt.payloads(c,'clusters')
    from flask import has_request_context,g
    if has_request_context() and getattr(g,'principal',None):
        from authorization import access
        allowed=access(c,g.principal,'dynamic:run')['clusters'];members=[s for s in members if s['id'] in allowed]
    if kind=='zone':members=[s for s in members if s['region']==o.get('area')]
    elif kind=='campus':
        if ident!='CAMPUS-DEMO':raise rt.BusinessError('资源园区不存在')
    elif kind!='all':raise rt.BusinessError('评估对象类型无效')
    if not members:raise rt.BusinessError('当前范围没有集群')
    return [('cluster',s['id']) for s in members]
def series(c,members,start=None,end=None):
    result={}
    for kind,ident in members:
        capacities=[sum(s['nodeCapacityCpu'][p] for s in rt.payloads(c,'clusters') if s['poolId']==ident) for p in range(3)] if kind=='pool' else [1,1,1]
        table={'cluster':'cluster_samples','service':'service_samples','pool':'pool_samples'}[kind];col=kind+'_id'
        cols=['cpu_a','cpu_b','cpu_c']+(['latency_a_ms','latency_b_ms','latency_c_ms','util_a_pct','util_b_pct','util_c_pct'] if kind!='pool' else [])
        where=col+'=?';params=[ident]
        if start is not None:where+=' AND time>=?';params.append(str(start))
        if end is not None:where+=' AND time<?';params.append(str(end))
        rows=c.execute('SELECT substr(time,1,13)||\':00:00\' AS hour,'+','.join('AVG('+k+') AS '+k for k in cols)+' FROM '+table+' WHERE '+where+' GROUP BY substr(time,1,13)',params)
        for r in rows:
            key=date(r['hour']);a=[r[k] for k in ['cpu_a','cpu_b','cpu_c']]
            values={'load':a,'latency':[r[k] for k in ['latency_a_ms','latency_b_ms','latency_c_ms']] if kind!='pool' else [None]*3,'utilization':[r[k] for k in ['util_a_pct','util_b_pct','util_c_pct']] if kind!='pool' else [round(v/capacities[p]*100,3) for p,v in enumerate(a)]}
            if key not in result:result[key]={m:[[] for _ in P] for m in values}
            for m in values:
                for p,v in enumerate(values[m]):
                    if v is not None:result[key][m][p].append(v)
    return {t:{m:[rounded(sum(a)/(len(a) if m!='load' else 1)) if len(a)==len(members) else None for a in vals] for m,vals in metrics.items()} for t,metrics in result.items()}
def conditions(c,b,evaluation=False):
    if b.get('model') not in MODELS or b.get('metric') not in ['load','latency','utilization']:raise rt.BusinessError('模型或指标无效')
    start,end=date(b.get('start')),date(b.get('end'));h=int(b.get('horizon',0))
    if start.minute or end.minute or start>=end or (end-start).total_seconds()>167*3600 or not 1<=h<=24:raise rt.BusinessError('请选择整点时间，范围最多168小时，步长1至24小时')
    last=date(rt.seed('dashboard')['meta']['asOf']+' 23:00:00')
    if end>last:raise rt.BusinessError('历史结束时间不能超过仿真数据最后观测时间 '+str(last))
    return start,end,h
def prediction(data,t,origin,model,metric):
    days=MODELS[model][1];source=t-timedelta(days=days)
    while source>origin:source-=timedelta(days=days)
    return data.get(source,{}).get(metric,[None]*3)
def scalar(values,metric):return rounded(sum(values)/(1 if metric=='load' else 3)) if all(v is not None for v in values) else None
def evaluate(c,b):
    start,end,h=conditions(c,b,True);members=resolve(c,b.get('object'));data=series(c,members,start-timedelta(days=7),end+timedelta(hours=1));times=[start+timedelta(hours=i) for i in range(int((end-start).total_seconds()/3600)+1)];metric=b['metric']
    actual=[scalar(data.get(t,{}).get(metric,[None]*3),metric) for t in times];predicted=[scalar(prediction(data,t,t-timedelta(hours=h),b['model'],metric),metric) for t in times]
    m=metrics(actual,predicted)
    if not m['samples']:raise rt.BusinessError('所选时间、对象或指标没有足够历史采样用于回测')
    return {'times':[ms(t) for t in times],'actual':actual,'predicted':predicted,'errors':[rounded(p-a) if a is not None and p is not None else None for a,p in zip(actual,predicted)],'metrics':m,'object':b['object'],'conditions':{k:b[k] for k in ['start','end','model','metric','horizon']},'memberCount':len(members) if len(members)>1 else None}
def forecast(c,b):
    start,end,h=conditions(c,b);obj=b.get('object');members=resolve(c,obj);data=series(c,members,start-timedelta(days=7),end+timedelta(hours=1));history=[start+timedelta(hours=i) for i in range(int((end-start).total_seconds()/3600)+1)];future=[end+timedelta(hours=i+1) for i in range(h)]
    if not any(t in data for t in history):raise rt.BusinessError('所选对象没有历史采样，请先选择有采样的服务或集群')
    out={'object':obj,'conditions':{k:v for k,v in b.items() if k!='object'},'historyTimes':[ms(t) for t in history],'futureTimes':[ms(t) for t in future],'labels':{'history':[str(t)[:16] for t in history],'forecast':[str(t)[:16] for t in future]},'modelMetrics':[],'actualFuture':[None]*h,'source':'SQLite仿真采样 / 因果同期基线'}
    for metric in ['load','latency','utilization']:
        out[metric]={'nodes':{p:{'history':[data.get(t,{}).get(metric,[None]*3)[i] for t in history],'forecast':[prediction(data,t,end,b['model'],metric)[i] for t in future]} for i,p in enumerate(P)}}
    for model,(label,_) in MODELS.items():
        row={'key':model,'label':label}
        for metric in ['latency','utilization']:
            curve=[]
            for step in range(1,h+1):
                a=[scalar(data.get(t,{}).get(metric,[None]*3),metric) for t in history];p=[scalar(prediction(data,t,t-timedelta(hours=step),model,metric),metric) for t in history];m=metrics(a,p);curve.append({'horizon':step,'accuracy':rounded(max(0,100-m['mape'])) if m['mape'] is not None else None})
            row[metric+'Curve']=curve;row[metric]={'accuracy':curve[-1]['accuracy']}
        out['modelMetrics'].append(row)
    return out

def imbalance(a):
    vals=[abs(v) for v in a];peak=max(vals);return rounded((peak-min(vals))/peak*100) if peak>0 else 0

def compare(before,after,capacity,times):
    def summary(rows):
        sums=[sum(a) for a in rows];peak=max(sums);valley=min(sums)
        return {'peak':rounded(peak),'valley':rounded(valley),'ratio':rounded(peak/valley) if valley>.001 else None,'peakIndex':sums.index(peak)}
    a,b=summary(before),summary(after);br=[rounded(max(abs(v[p]) for v in before)/capacity[p]*100) for p in range(3)];ar=[rounded(max(abs(v[p]) for v in after)/capacity[p]*100) for p in range(3)];changes=[rounded(y-x) for x,y in zip(br,ar)];bu=max(imbalance([v/capacity[p]*100 for p,v in enumerate(row)]) for row in before);au=max(imbalance([v/capacity[p]*100 for p,v in enumerate(row)]) for row in after);most=P[max(range(3),key=lambda i:abs(changes[i]))]
    return {'beforeRates':br,'afterRates':ar,'changes':changes,'beforeSummary':a,'afterSummary':b,'beforeU':bu,'afterU':au,'maxRate':max(ar),'spread':rounded(max(ar)-min(ar)),'most':most,'peakTime':str(times[b['peakIndex']])[:16],'summary':f'{most}节点负载率变化最大；按节点 CPU 利用率归一化计算，负载偏斜度 {bu}% → {au}%。结果为同期基线叠加业务资源负载情景，不代表实测。'}
def shape(t,f):
    h=t.hour
    if f['equipment']=='定时任务':return .9 if h>=18 or h<6 else .25
    if f['equipment']=='批处理作业':return .95 if 8<=h<18 else .35
    if f['loadType']=='关键服务':return .9
    if f['loadType']=='弹性任务':return .85 if 8<=h<18 else .4
    return .55+.35*(math.sin((h-6)*math.pi/12)+1)/2

def business(c,b,node=None):
    f=b.get('form') or {};cond=b.get('conditions') or {};conditions(c,cond);target=cluster(c,f.get('clusterId'));typ=f.get('type');placement=f.get('placement');req=float(f.get('requestedLoad',0));existing=float(f.get('existingLoad') or 0);period=int(f.get('period',0));end=date(cond['end']);on=date(f.get('commission'))
    if typ not in ['部署','扩容','迁移','下线'] or placement not in ['单节点','多节点分片','多节点副本'] or f.get('loadType') not in rt.LOAD_TYPES or not 0<req<=1000 or period not in [4,8,12,24] or not end+timedelta(hours=1)<=on<=end+timedelta(hours=period):raise rt.BusinessError('业务参数、上线时间或资源负载值无效')
    if not all(str(f.get(k,'')).strip() for k in ['serviceId','serviceName','equipment']):raise rt.BusinessError('请填写服务编号、名称和任务类型')
    if cond.get('objectClusterId') and target['id']!=cond['objectClusterId']:raise rt.BusinessError('业务集群必须与预测对象一致')
    if cond.get('kind')=='pool' and target['poolId']!=cond.get('objectId'):raise rt.BusinessError('集群不属于当前资源池')
    existing_user=next((u for u in rt.active_users(c) if u['serviceId']==f['serviceId']),None)
    if typ=='部署' and existing_user:raise rt.BusinessError('部署服务编号已存在，请更换编号或选择其他业务类型')
    if typ!='部署':
        if not existing_user:raise rt.BusinessError('存量业务必须选择基础库中已存在的服务')
        expected=f.get('sourceClusterId') if typ=='迁移' else target['id']
        if existing_user['clusterId']!=expected or existing_user['placementMode']!=placement:raise rt.BusinessError('存量服务集群或部署类型与档案不一致')
        known=existing_user['verifiedNode'] if existing_user['verifiedNode'] in P else existing_user['originalNode']
        if placement=='单节点' and (known not in P or known!=f.get('originalNode')):raise rt.BusinessError('存量服务原节点归属未确认或与档案不符，请先在基础库校核')
        if existing<=0 or (typ=='扩容' and req<=existing) or (typ in ['迁移','下线'] and req>existing):raise rt.BusinessError('原资源负载与申请资源负载不符合业务规则')
    node=node or f.get('proposedNode')
    if placement=='单节点' and (f.get('originalNode') if typ=='下线' else node) not in P:raise rt.BusinessError('请选择适用节点归属')
    times=[end+timedelta(hours=i+1) for i in range(period)];data=series(c,[('cluster',target['id'])],end-timedelta(days=7),end+timedelta(hours=1));before=[prediction(data,t,end,cond['model'],'load') for t in times]
    if any(v is None for row in before for v in row):raise rt.BusinessError('同期基线采样不足，无法计算业务预测')
    delta_rated=req-existing if typ=='扩容' else -req if typ=='下线' else req;delta=[rounded(delta_rated*shape(t,f)) if t>=on else 0 for t in times];after=[list(a) for a in before]
    for i,t in enumerate(times):
        for p in range(3):
            change=0
            if placement!='单节点':change=delta[i]/3
            elif typ=='下线':change=delta[i] if P[p]==f['originalNode'] else 0
            elif typ=='扩容' and node!=f['originalNode'] and t>=on:change=(-existing if P[p]==f['originalNode'] else req if P[p]==node else 0)*shape(t,f)
            elif P[p]==node:change=delta[i]
            after[i][p]=rounded(after[i][p]+change)
    if any(value<0 for row in after for value in row):raise rt.BusinessError('下线或迁移量超过预测时段的可释放资源')
    source=None
    if typ=='迁移':
        if f.get('sourceClusterId')==target['id']:raise rt.BusinessError('迁移原集群和目标集群不能相同')
        origin=cluster(c,f.get('sourceClusterId'));d=series(c,[('cluster',origin['id'])],end-timedelta(days=7),end+timedelta(hours=1));base=[prediction(d,t,end,cond['model'],'load') for t in times]
        if any(v is None for row in base for v in row):raise rt.BusinessError('原集群采样不足')
        changed=[[rounded(v-(delta[i]/3 if placement!='单节点' else delta[i] if P[p]==f['originalNode'] else 0)) for p,v in enumerate(a)] for i,a in enumerate(base)]
        if any(value<0 for row in changed for value in row):raise rt.BusinessError('原集群可释放资源不足')
        source={'cluster':origin,'before':base,'after':changed,'comparison':compare(base,changed,origin['capacity'],times)}
    return {'id':str(uuid.uuid4()),'input':f,'conditions':cond,'target':target,'times':[ms(t) for t in times],'before':before,'after':after,'delta':delta,'deltaRated':delta_rated,'node':('ABC' if placement!='单节点' else f['originalNode'] if typ=='下线' else node),'comparison':compare(before,after,target['capacity'],times),'source':source,'signature':rt.j(f),'predictedAt':rt.now(),'modelSource':'后端同期基线 + 业务情景叠加'}

def recommend(c,result):
    f=result['input']
    if f['placement']!='单节点' or f['type'] not in ['部署','扩容']:raise rt.BusinessError('仅支持单节点部署、扩容接入推荐')
    candidates=[]
    for node in P:
        plan=business(c,{'form':f,'conditions':result['conditions']},node);m=plan['comparison'];candidates.append({'node':node,'result':plan,'score':rounded(m['afterU']+max(0,m['maxRate']-100)*2),'feasible':m['maxRate']<=100})
    candidates.sort(key=lambda r:(not r['feasible'],r['score'],r['result']['comparison']['spread']));best=candidates[0];m=best['result']['comparison']
    return {'candidates':candidates,'best':best,'reason':f"基于后端同期基线和申请资源负载，{best['node']}节点方案最大负载率{m['maxRate']}%，节点利用率偏斜度{m['afterU']}%；按负载偏斜度及超容量惩罚评分。"+('当前容量约束内可行。' if best['feasible'] else '全部方案超容量，请调整申请。')}

def load_run(c,ident):
    row=c.execute('SELECT * FROM forecast_runs WHERE id=?',(ident,)).fetchone()
    if not row:raise rt.BusinessError('预测结果不存在，请重新计算',404)
    if row['revision']!=rt.revision(c):raise rt.BusinessError('业务数据已变化，请重新计算预测后再推荐或生成工单',409)
    return json.loads(row['payload'])
