"""Bounded read APIs: SQL filtering, keyset pages and indexed time windows.

The Vue UI uses module reads in view_api and these bounded reads. The legacy
bootstrap remains available for compatibility and regression comparisons.
"""
import json
from datetime import datetime
from flask import Blueprint,g,jsonify,request
import authorization as auth
from simulation import runtime as rt

blueprint=Blueprint('scale_reads',__name__,url_prefix='/api/platform/v2')

def ensure_indexes(c):
    c.execute('CREATE INDEX IF NOT EXISTS services_cluster_cursor ON services(cluster_id,id)')
    c.execute('CREATE INDEX IF NOT EXISTS orders_service_scope ON work_orders(service_id,worker_id,cluster_id)')

def scope_parts(c,user,permission):
    clusters=rt.payloads(c,'clusters');roles=auth.roles(c);upper=auth._cluster_set(user['scope'],clusters)
    allowed=set();own=False
    for code in user['roles']:
        role=roles.get(code)
        if not role or role['status']!='启用' or permission not in role['permissions']:continue
        if role['scope']['type']=='SELF' or user['scope']['type']=='SELF':own=True
        else:allowed|=auth._cluster_set(role['scope'],clusters)&upper
    return allowed,own,upper

def service_scope(c,user,permission):
    """Match role/account intersection and SELF ownership without loading services."""
    auth.require(permission)
    allowed,own,upper=scope_parts(c,user,permission)
    clauses=['s.cluster_id IN (SELECT value FROM json_each(?))'];params=[rt.j(sorted(allowed))]
    if own:
        own_sql="EXISTS (SELECT 1 FROM work_orders wo WHERE wo.service_id=s.id AND ((wo.worker_id=? AND ? IS NOT NULL) OR json_extract(wo.payload,'$.createdBy')=? )"
        params.extend([user.get('workerId'),user.get('workerId'),user['id']])
        if user['scope']['type']!='SELF':
            own_sql+=' AND wo.cluster_id IN (SELECT value FROM json_each(?))';params.append(rt.j(sorted(upper)))
        clauses.append(own_sql+')')
    return '('+' OR '.join(clauses)+") AND COALESCE(json_extract(s.payload,'$.archived'),0)=0",params

def integer(name,default,low,high):
    try:value=int(request.args.get(name,default))
    except (ValueError,TypeError):raise rt.BusinessError(name+' 必须为整数') from None
    if not low<=value<=high:raise rt.BusinessError(name+' 超出范围')
    return value

@blueprint.after_request
def timing(response):
    import time
    response.headers['Cache-Control']='private, no-store'
    response.headers['Server-Timing']='app;dur='+str(round((time.perf_counter()-g.started)*1000,2))
    return response

@blueprint.get('/services')
def services():
    if request.args.get('view')=='baselib':
        from view_api import respond_view
        return respond_view('baselib')
    limit=integer('limit',50,1,200);cursor=request.args.get('after','')
    if len(cursor)>100:raise rt.BusinessError('游标过长')
    with rt.connection() as c:
        where,params=service_scope(c,g.principal,'data:view')
        cluster=request.args.get('clusterId')
        if cluster:where+=' AND s.cluster_id=?';params.append(cluster)
        rows=c.execute('SELECT s.id,s.payload FROM services s WHERE '+where+' AND s.id>? ORDER BY s.id LIMIT ?',params+[cursor,limit+1]).fetchall()
        more=len(rows)>limit;rows=rows[:limit]
        fields=['id','serviceId','serviceName','clusterId','clusterName','region','placementMode','originalNode','verifiedNode','checkStatus','updatedAt']
        items=[]
        for row in rows:
            payload=json.loads(row['payload']);items.append({key:payload.get(key) for key in fields})
        return jsonify({'items':items,'nextCursor':rows[-1]['id'] if more else None,'hasMore':more,'limit':limit,'revision':rt.revision(c)})

@blueprint.get('/telemetry')
def telemetry():
    permission='profile:view' if request.args.get('view')=='profile' else 'data:view'
    auth.require(permission)
    ident=request.args.get('serviceId','')
    if not ident or len(ident)>100:raise rt.BusinessError('请选择有效服务')
    try:
        start=datetime.fromisoformat(request.args.get('start',''));end=datetime.fromisoformat(request.args.get('end',''))
    except ValueError:raise rt.BusinessError('请提供有效 start/end 时间窗口') from None
    if start.tzinfo or end.tzinfo or not 0<(end-start).total_seconds()<=31*86400:raise rt.BusinessError('时间窗口须大于0且不超过31天，使用演示本地时间')
    bucket=integer('bucketMinutes',60,15,1440)
    if bucket not in [15,60,1440]:raise rt.BusinessError('bucketMinutes 仅支持15、60、1440')
    if (end-start).total_seconds()/(bucket*60)>2000:raise rt.BusinessError('返回桶数超过2000，请缩短窗口或增大采样粒度')
    a=start.isoformat(' ',timespec='seconds');b=end.isoformat(' ',timespec='seconds')
    with rt.connection() as c:
        where,params=service_scope(c,g.principal,permission)
        if not c.execute('SELECT 1 FROM services s WHERE s.id=? AND '+where,[ident]+params).fetchone():raise rt.BusinessError('服务不存在或不在授权范围',404)
        # The entity/time primary key restricts raw rows before aggregation.
        expression={15:'substr(time,1,16)',60:"substr(time,1,13)||':00'",1440:'substr(time,1,10)'}[bucket]
        rows=c.execute('SELECT '+expression+''' bucket,COUNT(*) samples,AVG(cpu_used) cpuUsed,
            MAX(cpu_used) cpuPeak,AVG(latency_a_ms) latencyA,AVG(latency_b_ms) latencyB,AVG(latency_c_ms) latencyC,
            AVG(util_a_pct) utilizationA,AVG(util_b_pct) utilizationB,AVG(util_c_pct) utilizationC
            FROM service_samples WHERE service_id=? AND time>=? AND time<? GROUP BY bucket ORDER BY bucket LIMIT 2001''',(ident,a,b)).fetchall()
        return jsonify({'serviceId':ident,'start':a,'end':b,'bucketMinutes':bucket,'items':[dict(row) for row in rows],
                        'units':{'cpuUsed':'vCPU','cpuPeak':'vCPU','latency':'ms'},'rangeSemantics':'start-inclusive/end-exclusive','revision':rt.revision(c)})
