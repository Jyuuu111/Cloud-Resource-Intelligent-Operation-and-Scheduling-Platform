"""Scoped, module-specific reads for the Vue UI; no compatibility snapshots."""
import json,math
from collections import Counter,defaultdict
from datetime import datetime,timedelta
from flask import Blueprint,g,jsonify,request,Response
import authorization as auth
from simulation import runtime as rt
from scale_api import service_scope,scope_parts,integer,timing
from admin_domain import config_rows,risk_grade,model_config
from summary_cache import summaries

blueprint=Blueprint('view_reads',__name__,url_prefix='/api/platform/v2')
blueprint.after_request(timing)
PERMISSIONS={'dashboard':'business:view','baselib':'data:view','profile':'profile:view','balance':'risk:view','dynamic':'dynamic:view','workorder':'workorder:view'}

def meta(c):
    return {r['key']:json.loads(r['value']) for r in c.execute("SELECT * FROM metadata WHERE key NOT LIKE 'runtime_%'")}

def filters():
    raw=request.args.get('filters','{}')
    if len(raw)>5000:raise rt.BusinessError('筛选条件过长')
    try:value=json.loads(raw)
    except ValueError:raise rt.BusinessError('筛选格式错误') from None
    if not isinstance(value,dict) or any(not isinstance(v,(str,int,float,bool)) or len(str(v))>200 for v in value.values()):raise rt.BusinessError('筛选条件无效')
    return value

def catalogs(c,permission):
    allowed,_,_=scope_parts(c,g.principal,permission)
    clusters=[s for s in rt.payloads(c,'clusters') if s['id'] in allowed]
    pools=[p for p in rt.payloads(c,'pools') if any(s['poolId']==p['id'] for s in clusters) and all(s['id'] in allowed for s in rt.payloads(c,'clusters') if s['poolId']==p['id'])]
    centers=[s for s in rt.payloads(c,'centers') if s['id'] in {x['centerId'] for x in clusters}]
    return {'clusters':clusters,'pools':pools,'centers':centers}

def order_scope(c,permission='workorder:view',alias='o'):
    allowed,own,upper=scope_parts(c,g.principal,permission)
    clauses=[alias+'.cluster_id IN (SELECT value FROM json_each(?))'];params=[rt.j(sorted(allowed))]
    if own:
        clause=f"(({alias}.worker_id=? AND ? IS NOT NULL) OR json_extract({alias}.payload,'$.createdBy')=?)"
        params.extend([g.principal.get('workerId'),g.principal.get('workerId'),g.principal['id']])
        if g.principal['scope']['type']!='SELF':clause+=' AND '+alias+'.cluster_id IN (SELECT value FROM json_each(?))';params.append(rt.j(sorted(upper)))
        clauses.append('('+clause+')')
    return '('+' OR '.join(clauses)+')',params

def contains(column,value,where,params):
    if value:where+=' AND instr(lower(COALESCE('+column+",'')),lower(?))>0";params.append(str(value).strip())
    return where

def service_query(c,permission,f,profile=False):
    where,params=service_scope(c,g.principal,permission)
    for key in ['serviceId','serviceName','clusterName','region','assetId']:
        value=f.get(key) or (f.get('cluster') if key=='clusterName' else '')
        where=contains("json_extract(s.payload,'$."+key+"')",value,where,params)
    for key in ['placementMode','originalNode','verifiedNode','serviceType','usageCategory']:
        value=f.get(key) or (f.get('category') if key=='usageCategory' else '')
        if value:where+=" AND json_extract(s.payload,'$."+key+"')=?";params.append(value)
    if f.get('search'):
        where+=" AND (instr(lower(json_extract(s.payload,'$.serviceId')),lower(?))>0 OR instr(lower(json_extract(s.payload,'$.serviceName')),lower(?))>0)";params.extend([f['search']]*2)
    if f.get('updatedDate'):where+=" AND substr(json_extract(s.payload,'$.updatedAt'),1,10)=?";params.append(f['updatedDate'])
    if f.get('missing') or f.get('card')=='missing':where+=" AND (s.original_node='UNKNOWN' OR s.verified_node='UNKNOWN')"
    if profile:
        for key,col in [('loadType','p.current_type'),('checkStatus','p.review_status')]:
            if f.get(key):where+=' AND '+col+'=?';params.append(f[key])
        group=f.get('group')
        if group in ['protect','adjustable']:where+=' AND p.current_type=?';params.append('关键服务' if group=='protect' else '弹性任务')
        if group=='review':where+=' AND '+review_condition()
    elif f.get('checkStatus'):where+=" AND json_extract(s.payload,'$.checkStatus')=?";params.append(f['checkStatus'])
    return where,params

def review_condition():
    return """(p.review_status NOT IN ('已确认','已修正') OR p.current_type NOT IN ('关键服务','弹性任务','常规服务')
      OR json_type(p.payload,'$.features.avg') NOT IN ('real','integer') OR json_type(p.payload,'$.features.avg') IS NULL
      OR json_type(p.payload,'$.features.max') NOT IN ('real','integer') OR json_type(p.payload,'$.features.max') IS NULL
      OR json_type(p.payload,'$.features.cv') NOT IN ('real','integer') OR json_type(p.payload,'$.features.cv') IS NULL
      OR json_type(p.payload,'$.features.valleyRatio') NOT IN ('real','integer') OR json_type(p.payload,'$.features.valleyRatio') IS NULL
      OR COALESCE(json_array_length(p.payload,'$.series96'),0)<>96
      OR EXISTS (SELECT 1 FROM json_each(p.payload,'$.series96') j WHERE j.type NOT IN ('integer','real'))
      OR (p.current_type='关键服务' AND COALESCE(json_extract(s.payload,'$.continuityRequired'),0)<>1)
      OR (p.current_type='弹性任务' AND COALESCE(json_extract(s.payload,'$.adjustable'),0)<>1)
      OR (s.placement_mode='单节点' AND s.verified_node NOT IN ('A','B','C')))"""

def paging(c,table,where,params,columns='s.payload',alias='s'):
    limit=integer('limit',10,1,200);page=integer('page',1,1,100000)
    total=c.execute('SELECT COUNT(*) FROM '+table+' WHERE '+where,params).fetchone()[0]
    page=min(page,max(1,math.ceil(total/limit)));after=request.args.get('after')
    if after is not None and len(after)>100:raise rt.BusinessError('游标过长')
    clause=where;values=list(params)
    if after is not None:clause+=' AND '+alias+'.id>?';values.append(after);offset=0
    else:offset=(page-1)*limit
    rows=c.execute('SELECT '+columns+' FROM '+table+' WHERE '+clause+' ORDER BY '+alias+'.id LIMIT ? OFFSET ?',values+[limit,offset]).fetchall()
    return rows,{'total':total,'page':page,'limit':limit,'pages':max(1,math.ceil(total/limit)),'nextCursor':rows[-1]['id'] if rows and page*limit<total else None}

def base_stats(c):
    where,params=service_query(c,'data:view',{})
    row=c.execute("SELECT COUNT(*) total,SUM(json_extract(s.payload,'$.checkStatus')='已校核') checked,SUM(json_extract(s.payload,'$.checkStatus')='待校核') pending,SUM(s.original_node='UNKNOWN' OR s.verified_node='UNKNOWN') missing,COUNT(DISTINCT s.cluster_id) clusters FROM services s WHERE "+where,params).fetchone()
    return {k:row[k] or 0 for k in row.keys()}

def base_view(c,f):
    where,params=service_query(c,'data:view',f);rows,p=paging(c,'services s',where,params,'s.id,s.payload')
    records=[json.loads(r['payload']) for r in rows]
    for r in records:r.pop('simulationParameters',None)
    cat=catalogs(c,'data:view');q,a=service_query(c,'data:view',{})
    groups=[dict(r) for r in c.execute("SELECT json_extract(s.payload,'$.clusterName') name,COUNT(*) count FROM services s WHERE "+q+' GROUP BY s.cluster_id',a)]
    return {**cat,'records':records,'paging':p,'stats':base_stats(c),'clusterGroups':groups}

def balance_view(c):
    allowed,_,_=scope_parts(c,g.principal,'risk:view');cat=catalogs(c,'risk:view');pool_ids={p['id'] for p in cat['pools']}
    alarms=[json.loads(r[0]) for r in c.execute('SELECT payload FROM alarms WHERE cluster_id IN (SELECT value FROM json_each(?))',(rt.j(sorted(allowed)),))]
    by_alarm={a['id']:a for a in alarms};rules=config_rows(c,'riskRules')
    originals=rt.seed('balance')['data']['records'];records=[]
    overlays={(r['kind'],r['id']):json.loads(r['payload']) for r in c.execute('SELECT * FROM runtime_overrides')}
    for original in originals:
        if not ((original['kind']=='cluster' and original['id'] in allowed) or (original['kind']=='pool' and original['id'] in pool_ids)):continue
        row={**original,**by_alarm.get(original.get('alarmId'),{}),**overlays.get(('alarm',original['id']),{})};row['id']=original['id'];row['alarmId']=original.get('alarmId')
        for key,value in [('owner','未分配'),('maintenance',None),('followup',None),('closure',None),('eligible',False)]:row.setdefault(key,value)
        row['history']=[{**h,'id':h.get('id',row['id']+'-H'+str(i)),'type':h.get('type',h.get('result','告警记录')),'content':h.get('content',h.get('result',''))} for i,h in enumerate(row.get('history',[]))]
        applicable=[r for r in rules if r.get('适用区域')=='全部' or row['region'] in r.get('适用区域','').split(',')]
        row['risk'],row['matchedRuleIds']=risk_grade(row['samples'],applicable);row['riskRuleVersion']=max([r['version'] for r in applicable] or [0]);records.append(row)
    by={r['id']:r for r in records}
    for a in alarms:
        r=by[a['clusterId']];a.update(risk=r['risk'],riskLevel={'轻度':'low','中度':'medium','严重':'high'}[r['risk']],matchedRuleIds=r['matchedRuleIds'])
    where,args=service_scope(c,g.principal,'risk:view');counts={}
    for r in c.execute('SELECT s.cluster_id,cl.pool_id,COUNT(*) FROM services s JOIN clusters cl ON cl.id=s.cluster_id WHERE '+where+' GROUP BY s.cluster_id,cl.pool_id',args):
        counts[r[0]]=r[2];counts[r[1]]=counts.get(r[1],0)+r[2]
    return {'records':records,'alarms':alarms,'serviceCounts':counts}

def order_filters(c,f,permission='workorder:view'):
    where,params=order_scope(c,permission)
    for key in ['id','serviceId']:where=contains('o.id' if key=='id' else "json_extract(o.payload,'$.serviceId')",f.get(key),where,params)
    for key,col in [('status','o.status'),('businessType','o.business_type'),('cluster',"json_extract(o.payload,'$.cluster')"),('worker',"json_extract(o.payload,'$.worker')"),('level',"json_extract(o.payload,'$.level')"),('policyId',"json_extract(o.payload,'$.policyId')")]:
        if f.get(key):where+=' AND '+col+'=?';params.append(f[key])
    for key,path in [('recommendedNode','$.recommendation.node'),('actualNode','$.actualNode')]:
        if f.get(key):
            if f[key]=='none':where+=" AND COALESCE(json_extract(o.payload,'"+path+"'),'')=''"
            else:where+=" AND json_extract(o.payload,'"+path+"')=?";params.append(f[key])
    if f.get('start'):where+=" AND substr(json_extract(o.payload,'$.createdAt'),1,10)>=?";params.append(f['start'])
    if f.get('end'):where+=" AND substr(json_extract(o.payload,'$.createdAt'),1,10)<=?";params.append(f['end'])
    if str(f.get('overdue',''))=='1':where+=" AND (o.status='已超时' OR (o.status NOT IN ('已完成','已闭环') AND length(json_extract(o.payload,'$.deadline'))>=19 AND json_extract(o.payload,'$.deadline')<?))";params.append(rt.now())
    return where,params

def hydrate_orders(c,rows):
    result=[]
    for row in rows:
        o=json.loads(row['payload']);urow=c.execute('SELECT payload FROM services WHERE id=?',(o.get('serviceKey'),)).fetchone();u=json.loads(urow[0]) if urow else {}
        prow=c.execute('SELECT payload FROM service_profiles WHERE service_id=?',(o.get('serviceKey'),)).fetchone();p=json.loads(prow[0]) if prow else {}
        o['serviceName']=u.get('serviceName',o.get('serviceName'));o['serviceId']=u.get('serviceId',o.get('serviceId'));o['overdue']=o['status']=='已超时' or (o['status'] not in ['已完成','已闭环'] and len(o.get('deadline',''))>=19 and o['deadline']<rt.now())
        a=c.execute('SELECT payload FROM alarms WHERE id=?',(o.get('alarmId'),)).fetchone();a=json.loads(a[0]) if a else None
        o['alarms']=[{'id':a['id'],'type':a['type'],'cluster':a['clusterName'],'status':a['status'],'metric':f"最大CPU利用率负载偏斜度 {a['maxUtilizationSkew']}%"}] if a else []
        o['userProfile']={'loadType':p.get('currentType','待识别'),'load':(p.get('features') or {}).get('avg'),'controlled':'是' if u.get('controlled') else '否','adjustable':'是' if u.get('adjustable') else '否'}
        for file in o.get('attachments',[]):
            if file.get('path'):file['data']='/api/platform/attachments/'+file['id']
        result.append(o)
    return result

def order_summary(c):
    where,params=order_scope(c)
    statuses=[{'name':r[0],'value':r[1]} for r in c.execute('SELECT o.status,COUNT(*) FROM work_orders o WHERE '+where+' GROUP BY o.status',params)]
    types=[{'name':r[0],'value':r[1]} for r in c.execute('SELECT o.business_type,COUNT(*) FROM work_orders o WHERE '+where+' GROUP BY o.business_type',params)]
    latest=c.execute("SELECT MAX(MAX(substr(json_extract(o.payload,'$.createdAt'),1,10),COALESCE(CASE WHEN o.status IN ('已完成','已闭环') THEN substr(json_extract(o.payload,'$.records[#-1].time'),1,10) END,''))) FROM work_orders o WHERE "+where,params).fetchone()[0] or meta(c)['asOf']
    days=[(datetime.fromisoformat(latest)-timedelta(days=i)).strftime('%Y-%m-%d') for i in reversed(range(7))]
    created=dict(c.execute("SELECT substr(json_extract(o.payload,'$.createdAt'),1,10),COUNT(*) FROM work_orders o WHERE "+where+' GROUP BY 1',params))
    closed=dict(c.execute("SELECT substr(json_extract(o.payload,'$.records[#-1].time'),1,10),COUNT(*) FROM work_orders o WHERE "+where+" AND o.status IN ('已完成','已闭环') GROUP BY 1",params))
    groups={}
    for name,predicate in [('关键',"json_extract(o.payload,'$.level')='高'"),('常规',"COALESCE(json_extract(o.payload,'$.level'),'')<>'高'")]:
        rows=list(c.execute("SELECT o.business_type,COUNT(*),SUM(json_type(o.payload,'$.recommendation')='object'),SUM(o.status='待派单') FROM work_orders o WHERE "+where+' AND '+predicate+' GROUP BY o.business_type',params));total=sum(r[1] for r in rows);counts={r[0]:r[1] for r in rows}
        groups[name]={'newInstall':counts.get('部署',0),'capacityIncrease':counts.get('扩容',0),'accountCancellation':counts.get('下线',0),'temporaryResource':counts.get('迁移',0),'recommendedProgress':sum(r[2] or 0 for r in rows)/total*100 if total else 0,'surveyProgress':sum(r[3] or 0 for r in rows)/total*100 if total else 0}
    return {'statusDist':statuses,'typeDistribution':types,'totalOrders':sum(r['value'] for r in statuses),'groups':groups,'trend':{'labels':[d[5:] for d in days],'unit':'单','series':[{'name':'新增','data':[created.get(d,0) for d in days],'color':'#00bfff'},{'name':'闭环','data':[closed.get(d,0) for d in days],'color':'#2ee6a8'}]},'trend7Days':[{'date':d,'createdOrders':created.get(d,0),'completedOrders':closed.get(d,0)} for d in days]}

def work_view(c,f):
    where,params=order_filters(c,f);rows,p=paging(c,'work_orders o',where,params,'o.id,o.payload',alias='o');cat=catalogs(c,'workorder:view')
    centers={s['centerId'] for s in cat['clusters']};workers=[w for w in rt.payloads(c,'workers') if w.get('centerId') in centers or w['id']==g.principal.get('workerId')]
    scope,args=order_scope(c)
    for w in workers:
        counts=dict(c.execute('SELECT o.status,COUNT(*) FROM work_orders o WHERE '+scope+' AND o.worker_id=? GROUP BY o.status',args+[w['id']]))
        w['closed']=sum(counts.get(k,0) for k in ['已完成','已闭环']);w['active']=sum(counts.values())-w['closed'];w['rate']=None;w['score']=None
    return {**order_summary(c),'orders':hydrate_orders(c,rows),'workers':workers,'paging':p,'clusters':cat['clusters']}

def profile_record(c,row,day):
    u=json.loads(row['payload']);p=json.loads(row['profile']);u.pop('simulationParameters',None);ident=u['id']
    monthly=[dict(zip(['month','cpuHours','avgCpu','peakCpu','source'],r)) for r in c.execute('SELECT month,cpu_hours,avg_cpu,peak_cpu,source FROM monthly_features WHERE service_id=? ORDER BY month',(ident,))]
    seasons=defaultdict(list)
    for r in c.execute('SELECT season,requested_cpu FROM seasonal_profiles WHERE service_id=? ORDER BY season,hour',(ident,)):seasons[r[0]].append(r[1])
    return rt.normalize_profile(u,{**p,'monthly':monthly,'months':[m['cpuHours'] for m in monthly],'seasons':dict(seasons),'dailyCv':dict(c.execute('SELECT day,cv FROM service_daily_features WHERE service_id=? AND day>=? AND day<=? ORDER BY day',(ident,str(datetime.fromisoformat(day).date()-timedelta(days=30)),day)))})

def profile_summary(c,f):
    where,args=service_query(c,'profile:view',f,True)
    aggregate=c.execute("SELECT value FROM read_model_meta WHERE key='daily_features_v1'").fetchone()[0]
    key=(str(rt.db_path()),rt.db_path().stat().st_ino,rt.revision(c),'profile',where,rt.j(args),aggregate,meta(c)['asOf'],rt.now()[:7])
    return summaries.get(key,lambda:_profile_summary(c,f))

def _profile_summary(c,f):
    where,args=service_query(c,'profile:view',f,True);table='services s JOIN service_profiles p ON p.service_id=s.id';sql=' FROM '+table+' WHERE '+where
    count=c.execute('SELECT COUNT(*)'+sql,args).fetchone()[0]
    load=[{'name':r[0],'count':r[1],'percent':round(r[1]/count*100,1) if count else 0,'checked':r[2]} for r in c.execute("SELECT p.current_type,COUNT(*),SUM(p.review_status<>'待校验')"+sql+' GROUP BY 1',args)]
    distribution=[{'name':r[0],'value':r[1]} for r in c.execute("SELECT json_extract(s.payload,'$.serviceType'),COUNT(*)"+sql+' GROUP BY 1',args)]
    gauges=c.execute("SELECT AVG(json_extract(p.payload,'$.features.avg')>=10)*100,AVG(json_extract(p.payload,'$.features.valleyRatio'))*100,AVG(json_extract(p.payload,'$.features.loadFactor'))*100"+sql,args).fetchone()
    peak=[None]*24
    for r in c.execute("SELECT CAST(j.key AS INTEGER),SUM(j.value) FROM "+table+",json_each(p.payload,'$.series24') j WHERE "+where+' GROUP BY j.key',args):peak[r[0]]=round(r[1],3)
    months=sorted({r[0] for r in c.execute('SELECT m.month FROM monthly_features m JOIN services s ON s.id=m.service_id JOIN service_profiles p ON p.service_id=s.id WHERE '+where+' GROUP BY m.month',args)})
    trend={name:{m:None for m in months} for name in ['关键服务','弹性任务','常规服务']}
    for r in c.execute('SELECT p.current_type,m.month,SUM(m.cpu_hours) FROM monthly_features m JOIN services s ON s.id=m.service_id JOIN service_profiles p ON p.service_id=s.id WHERE '+where+' GROUP BY 1,2',args):
        if r[0] in trend:trend[r[0]][r[1]]=round(r[2],3)
    seasons={key:[None]*24 for key in ['spring','summer','autumn','winter']}
    for r in c.execute('SELECT t.season,t.hour,SUM(t.requested_cpu) FROM seasonal_profiles t JOIN services s ON s.id=t.service_id JOIN service_profiles p ON p.service_id=s.id WHERE '+where+' GROUP BY 1,2',args):seasons[r[0]][r[1]]=round(r[2],3)
    day=meta(c)['asOf'];start=str(datetime.fromisoformat(day).date()-timedelta(days=30));days=[];cv=defaultdict(dict)
    for r in c.execute("SELECT json_extract(s.payload,'$.serviceType'),d.day,AVG(d.cv) FROM service_daily_features d JOIN services s ON s.id=d.service_id JOIN service_profiles p ON p.service_id=s.id WHERE "+where+' AND d.day>=? AND d.day<=? GROUP BY 1,2',args+[start,day]):cv[r[0]][r[1]]=round(r[2],3);days.append(r[1])
    days=sorted(set(days));groups=['API服务','批处理','Web服务','开发服务','内部服务','边缘服务']
    now=datetime.fromisoformat(rt.now());this=now.strftime('%Y-%m');previous=(now.replace(day=1)-timedelta(days=1)).strftime('%Y-%m');year=str(now.year-1)+this[4:]
    births=dict(c.execute("SELECT substr(json_extract(s.payload,'$.createdAt'),1,7),COUNT(*)"+sql+' GROUP BY 1',args))
    return {'total':count,'loadSummary':load,'checked':sum(r['checked'] for r in load),'birthStats':{'current':births.get(this,0),'previous':births.get(previous,0),'lastYear':births.get(year,0)},'charts':{'distribution':distribution,'gauges':dict(zip(['largeResourceUserRatio','avgPeakValleyRate','comprehensiveLoadRate'],[round(v,3) if v is not None else 0 for v in gauges])),'peak':{'hours':[str(h)+'点' for h in range(24)],'data':peak,'unit':'vCPU'},'trend':{'months':months,'sensitive':list(trend['关键服务'].values()),'adjustable':list(trend['弹性任务'].values()),'general':list(trend['常规服务'].values())},'seasonal':{'seasons':seasons},'stability':{'months':days,'series':{g:[cv[g].get(d) for d in days] for g in groups}}}}

def profile_view(c,f):
    where,args=service_query(c,'profile:view',f,True);rows,p=paging(c,'services s JOIN service_profiles p ON p.service_id=s.id',where,args,'s.id,s.payload,p.payload profile');day=meta(c)['asOf']
    result={'records':[profile_record(c,r,day) for r in rows],'paging':p,**profile_summary(c,f),'clusters':catalogs(c,'profile:view')['clusters']}
    where,args=service_query(c,'profile:view',{**f,'group':''},True)
    result['groupCounts']={key:c.execute('SELECT COUNT(*) FROM services s JOIN service_profiles p ON p.service_id=s.id WHERE '+where+' AND '+clause,args).fetchone()[0] for key,clause in [('protect',"p.current_type='关键服务'"),('adjustable',"p.current_type='弹性任务'"),('review',review_condition())]}
    return result

def dynamic_view(c,f):
    cat=catalogs(c,'dynamic:view');risk=balance_view(c) if auth.can(g.principal,'risk:view') else {'records':[],'alarms':[]};by={r['id']:r for r in risk['records'] if r['kind']=='cluster'}
    q={**f,'region':f.get('zone',''),'search':''};where,args=service_query(c,'dynamic:view',q)
    levels={'低风险':'轻度','中风险':'中度','高风险':'严重'}
    if f.get('riskLevel'):where+=' AND s.cluster_id IN (SELECT value FROM json_each(?))';args.append(rt.j([k for k,r in by.items() if r['risk']==levels.get(f['riskLevel'])]))
    for key in ['domain','campus']:
        if f.get(key):where+=" AND json_extract(s.payload,'$."+key+"')=?";args.append(f[key])
    rows,p=paging(c,'services s',where,args,'s.id,s.payload');services=[json.loads(r['payload']) for r in rows];day=meta(c)['asOf'];end=str(datetime.fromisoformat(day).date()+timedelta(days=1));series={}
    for cluster in cat['clusters']:
        if cluster['id'] not in {u['clusterId'] for u in services}:continue
        series[cluster['id']]=[dict(r) for r in c.execute('SELECT * FROM cluster_samples WHERE cluster_id=? AND time>=? AND time<? ORDER BY time',(cluster['id'],day,end))]
    result=[]
    for u in services:
        samples=series.get(u['clusterId'],[]);r=by.get(u['clusterId']);u.pop('simulationParameters',None)
        own_where,own_args=service_query(c,'dynamic:view',{'clusterName':u['clusterName']})
        u['clusterStats']={'count':c.execute('SELECT COUNT(*) FROM services s WHERE '+own_where,own_args).fetchone()[0],'rank':c.execute('SELECT COUNT(*) FROM services s WHERE '+own_where+' AND s.id<=?',own_args+[u['id']]).fetchone()[0]}
        u.update({'area':u.get('domain','')+u.get('campus','')+u.get('region',''),'areaType':{'在线业务':'online','数据服务':'data','批处理业务':'batch'}.get(next((s['category'] for s in cat['clusters'] if s['id']==u['clusterId']),''),'online'),'node':u.get('verifiedNode') if u.get('verifiedNode') in rt.NODES else u.get('originalNode',''),'riskLevel':{'轻度':'低风险','中度':'中风险','严重':'高风险'}.get(r['risk'],'') if r else '未授权风险数据','balanceDegree':max((v['utilization_skew_pct'] for v in samples),default=None),'latencySeries':{node:[round(sum(v['latency_'+node.lower()+'_ms'] for v in samples[h*4:h*4+4])/len(samples[h*4:h*4+4]),4) if samples[h*4:h*4+4] else None for h in range(24)] for node in rt.NODES}});result.append(u)
    # Only list rows carry curves; catalogs carry the bounded cluster/pool directory.
    cfg=model_config(c);return {**cat,'services':services,'riskServices':result,'paging':p,'clusterDay':{},'predictionConfig':{'adapter':cfg['adapter'],'params':cfg['params'],'version':cfg['version']},'riskSummary':{key:sum(c.execute('SELECT COUNT(*) FROM services s WHERE '+where+' AND s.cluster_id=?',args+[ident]).fetchone()[0] for ident,r in by.items() if r['risk']==level) for key,level in [('low','轻度'),('medium','中度'),('high','严重')]}}

def dashboard_view(c):
    cat=catalogs(c,'data:view');where,args=service_query(c,'data:view',{}) if auth.can(g.principal,'data:view') else ('0',[])
    def grouped(key):return dict(c.execute("SELECT json_extract(s.payload,'$."+key+"'),COUNT(*) FROM services s WHERE "+where+' GROUP BY 1',args))
    count=c.execute('SELECT COUNT(*) FROM services s WHERE '+where,args).fetchone()[0]
    resources={key:round((c.execute("SELECT AVG(COALESCE(json_extract(s.payload,'$."+field+"'),0))*100 FROM services s WHERE "+where,args).fetchone()[0] or 0),2) for key,field in [('batchRatio','isBatch'),('autoscalingRatio','autoscalingEnabled'),('replicatedRatio','isReplicated')]}
    work=order_summary(c) if auth.can(g.principal,'workorder:view') else {'totalOrders':0,'statusDist':[],'trend7Days':[],'groups':{}}
    risk=balance_view(c) if auth.can(g.principal,'risk:view') else {'records':[],'alarms':[]}
    day=meta(c)['asOf'];end=str(datetime.fromisoformat(day).date()+timedelta(days=1));cluster_day={}
    candidates=[r for r in risk['records'] if r['kind']=='cluster']
    if candidates:
        def display_peak(row):
            values=[]
            for i in range(0,96,4):
                block=row['samples'][i:i+4];nodes=[math.floor(sum(s['nodes'][j] for s in block)/len(block)*100+.5)/100 for j in range(3)]
                values.append(math.floor((max(nodes)-min(nodes))/max(nodes)*10000+.5)/100 if max(nodes)>0 else 0)
            return max(values,default=0)
        worst=max(candidates,key=display_peak)
        cluster_day[worst['id']]=[dict(r) for r in c.execute('SELECT * FROM cluster_samples WHERE cluster_id=? AND time>=? AND time<? ORDER BY time',(worst['id'],day,end))]
    return {'dashboard':{'summary':{'centers':len(cat['centers']),'clusters':len(cat['clusters']),'services':count,'orders':work['totalOrders']},'clusterTypes':dict(Counter(s.get('clusterType','未分类') for s in cat['clusters'])),'risk':dict(Counter(a['riskLevel'] for a in risk['alarms'])),'serviceTypes':grouped('serviceType'),'usageCategories':grouped('usageCategory'),'resources':resources,'workorderStatuses':work['statusDist'],'regions':[{'name':r,'clusters':sum(s['region']==r for s in cat['clusters']),'services':grouped('region').get(r,0)} for r in sorted({s['region'] for s in cat['clusters']})],'trend7Days':work['trend7Days']},'balance':risk,'workorder':{**work,'orders':[]},'dynamic':{'clusterDay':cluster_day}}

def respond_view(name):
    if name not in PERMISSIONS:raise rt.BusinessError('页面不存在',404)
    auth.require(PERMISSIONS[name]);f=filters()
    with rt.connection() as c:
        c.execute('BEGIN')
        # Cache only serialized bytes, never a Flask response or a session cookie.
        # Include effective role definitions: a scope change may keep permissions
        # and business revision unchanged. The auth middleware still runs per GET.
        identity={k:g.principal.get(k) for k in ['id','roles','permissions','scope','workerId']}
        configuration=[tuple(r) for r in c.execute("SELECT module,id,json_extract(payload,'$.version') FROM admin_configs ORDER BY module,id")]
        aggregate=c.execute("SELECT value FROM read_model_meta WHERE key='daily_features_v1'").fetchone()[0]
        key=('view',str(rt.db_path()),rt.db_path().stat().st_ino,rt.revision(c),name,rt.j(sorted(request.args.items())),rt.j(identity),rt.j(auth.roles(c)),rt.j(configuration),aggregate,rt.now()[:16])
        def build():
            if name=='dashboard':pages=dashboard_view(c)
            else:pages={name:{'baselib':base_view,'balance':lambda c,f:balance_view(c),'profile':profile_view,'dynamic':dynamic_view,'workorder':work_view}[name](c,f)}
            if name=='balance' and any(f.get(k) for k in ['serviceId','serviceName','assetId']):
                where,args=service_query(c,'risk:view',{k:f.get(k,'') for k in ['serviceId','serviceName','assetId']})
                pages['balance']['linkedClusterIds']=[r[0] for r in c.execute('SELECT DISTINCT s.cluster_id FROM services s WHERE '+where,args)]
            return rt.j({'revision':rt.revision(c),'meta':meta(c),'authorization':{'principalId':g.principal['id'],'permissions':g.principal['permissions'],'scope':g.principal['scope']},'pages':pages,'catalog':catalogs(c,PERMISSIONS[name]),'view':name}).encode('utf-8')
        return Response(summaries.get(key,build),content_type='application/json; charset=utf-8')

@blueprint.get('/views/<name>')
def view(name):return respond_view(name)

@blueprint.get('/orders/<ident>')
def order_detail(ident):
    auth.require('workorder:view')
    with rt.connection() as c:
        where,args=order_scope(c);rows=c.execute('SELECT o.id,o.payload FROM work_orders o WHERE '+where+' AND o.id=?',args+[ident]).fetchall()
        if not rows:raise rt.BusinessError('工单不存在或不在授权范围',404)
        return jsonify({'item':hydrate_orders(c,rows)[0],'revision':rt.revision(c)})

@blueprint.get('/options/<module>')
def options(module):
    permission={'profile':'profile:view','dynamic':'dynamic:view','intake':'workorder:create'}.get(module)
    if not permission:raise rt.BusinessError('目录不存在',404)
    auth.require(permission)
    with rt.connection() as c:
        where,args=service_query(c,permission,{'search':request.args.get('search','')})
        cluster=request.args.get('clusterId','')
        if cluster:
            where+=' AND s.cluster_id'+('<>?' if request.args.get('exclude')=='1' else '=?');args.append(cluster)
        limit=integer('limit',50,1,200);rows=c.execute('SELECT s.id,s.payload FROM services s WHERE '+where+' AND s.id>? ORDER BY s.id LIMIT ?',args+[request.args.get('after',''),limit+1]).fetchall()
        items=[{k:json.loads(r['payload']).get(k) for k in ['id','serviceId','serviceName','clusterId','clusterName','placementMode','originalNode','verifiedNode','assetId']} for r in rows[:limit]]
        return jsonify({'items':items,'hasMore':len(rows)>limit,'nextCursor':items[-1]['id'] if len(rows)>limit else None,'catalog':catalogs(c,permission),'types':['部署','扩容','迁移','下线','负载治理','故障检修'],'maxRows':500,'revision':rt.revision(c)})

def export_csv(body):
    """Bounded, server-filtered export without constructing six other pages."""
    from admin_api import csv_response
    module=body.get('module');permission={'baselib':'data:export','profile':'profile:export','balance':'risk:export','workorder':'workorder:export','riskServices':'data:export'}.get(module)
    if not permission:raise rt.BusinessError('导出模块无效')
    auth.require(permission);f=body.get('filters',{});ids=body.get('ids')
    if not isinstance(f,dict) or len(rt.j(f))>5000 or any(not isinstance(v,(str,int,float,bool)) for v in f.values()):raise rt.BusinessError('导出筛选条件无效')
    if ids is not None and (not isinstance(ids,list) or len(ids)>10000 or any(not isinstance(v,str) for v in ids)):raise rt.BusinessError('导出记录无效，单次最多10000条')
    with rt.connection() as c:
        c.execute('BEGIN')
        if module=='balance':
            rows=balance_view(c)['records'];allowed,_,_=scope_parts(c,g.principal,permission);pools=catalogs(c,permission)['pools']
            rows=[r for r in rows if r['id'] in allowed or r['id'] in {p['id'] for p in pools}]
            if ids is not None:
                if not set(ids)<={r['id'] for r in rows}:raise rt.BusinessError('导出包含未授权记录',403)
                rows=[r for r in rows if r['id'] in ids]
            points=body.get('points',24)
            if type(points) is not int or points not in [24,48,96]:raise rt.BusinessError('采样粒度无效')
            from simulation.platform_api import balance_export_row
            rows=[balance_export_row(r,points) for r in rows]
        else:
            if module=='workorder':
                where,args=order_filters(c,f,permission);table='work_orders o';alias='o';columns='o.id,o.payload'
            else:
                where,args=service_query(c,permission,f,module=='profile');table='services s JOIN service_profiles p ON p.service_id=s.id' if module=='profile' else 'services s';alias='s';columns='s.id,s.payload,p.payload profile' if module=='profile' else 's.id,s.payload'
                if module=='riskServices':
                    risk={r['id']:r for r in balance_view(c)['records'] if r['kind']=='cluster'}
                    if f.get('zone'):where+=" AND json_extract(s.payload,'$.region')=?";args.append(f['zone'])
                    if f.get('riskLevel'):where+=' AND s.cluster_id IN (SELECT value FROM json_each(?))';args.append(rt.j([k for k,r in risk.items() if {'轻度':'低风险','中度':'中风险','严重':'高风险'}[r['risk']]==f['riskLevel']]))
            if ids is not None:where+=' AND '+alias+'.id IN (SELECT value FROM json_each(?))';args.append(rt.j(ids))
            records=c.execute('SELECT '+columns+' FROM '+table+' WHERE '+where+' ORDER BY '+alias+'.id LIMIT 10001',args).fetchall()
            if len(records)>10000:raise rt.BusinessError('筛选结果超过10000条，请缩小范围后导出')
            if ids is not None and {r['id'] for r in records}!=set(ids):raise rt.BusinessError('导出包含未授权或已变化记录',403)
            if module=='profile':rows=[profile_record(c,r,meta(c)['asOf']) for r in records]
            elif module=='workorder':rows=hydrate_orders(c,records)
            else:
                rows=[json.loads(r['payload']) for r in records]
                if module=='riskServices':
                    for r in rows:
                        a=risk.get(r['clusterId']);r['riskLevel']={'轻度':'低风险','中度':'中风险','严重':'高风险'}.get(a['risk'],'') if a else '';r['balanceDegree']=max((s['balance'] for s in a['samples']),default=None) if a else None
        fields={'baselib':[('serviceId','服务编号'),('serviceName','服务名称'),('region','所属区域'),('clusterName','集群名称'),('placementMode','部署类型'),('originalNode','原始节点'),('verifiedNode','校核节点'),('checkStatus','校核状态'),('updatedAt','更新时间')],
                'profile':[('serviceId','服务编号'),('serviceName','服务名称'),('clusterName','集群名称'),('originalType','原始分类'),('currentType','当前分类'),('features','资源特征'),('checkStatus','复核状态'),('reviewer','复核人'),('reviewNotes','复核说明')],
                'balance':[('alarmId','告警编号'),('clusterName','集群名称'),('poolName','资源池'),('region','所属区域'),('risk','风险等级'),('status','状态'),('points','采样点数'),('current','当前偏斜度'),('max','最大偏斜度'),('mean','平均偏斜度'),('peak','节点利用率峰值'),('duration','异常时长'),('owner','负责人')],
                'workorder':[('id','工单编号'),('businessType','业务类型'),('serviceId','服务编号'),('serviceName','服务名称'),('cluster','集群名称'),('status','状态'),('worker','负责人'),('createdAt','创建时间'),('recommendation','推荐方案'),('actualNode','实际节点')],
                'riskServices':[('serviceId','服务编号'),('serviceName','服务名称'),('clusterName','集群名称'),('riskLevel','风险等级'),('balanceDegree','集群偏斜度')]}[module]
        auth.event(c,'业务导出',module,after={'count':len(rows),'bounded':True},cluster_ids={r.get('clusterId',r['id']) for r in rows});c.commit();return csv_response(rows,fields)
