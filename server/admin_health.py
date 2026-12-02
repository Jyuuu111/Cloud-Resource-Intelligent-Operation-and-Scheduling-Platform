"""Administrative status from local database and recorded calls; no paid probes."""
import json
from ai import provider
from simulation import runtime as rt
import authorization as auth

def ai_health(c):
    config=provider.settings();configured=provider.configured()
    exists=c.execute("SELECT 1 FROM sqlite_master WHERE name='ai_reports'").fetchone()
    rows=list(c.execute('SELECT status,finished_at,payload FROM ai_reports ORDER BY rowid DESC LIMIT 20')) if exists else []
    last=rows[0] if rows else None;payload=json.loads(last['payload']) if last else {}
    status='未配置' if not configured else '已配置' if not last else '正常' if last['status']=='completed' else '分析中' if last['status']=='generating' else '异常'
    return {'model':config['model'],'configured':configured,'status':status,'lastCallAt':last['finished_at'] if last else None,
            'elapsedMs':payload.get('elapsedMs'),'reportCount':c.execute('SELECT COUNT(*) FROM ai_reports').fetchone()[0] if exists else 0,
            'errorRate':round(sum(r['status']=='failed' for r in rows)/len(rows)*100,1) if rows else None,
            'detail':('最近调用：'+last['status']+('；'+payload.get('error','') if payload.get('error') else '') if last else '尚无调用记录')+'；状态来自配置和已保存调用，检查不会请求模型。'}

def source_quality(c,user,row):
    allowed=auth.access(c,user,'data:view')
    regions=set(str(row.get('适用区域','全部')).split(','))
    clusters=[s for s in rt.payloads(c,'clusters') if s['id'] in allowed['clusters'] and ('全部' in regions or s['region'] in regions)]
    ids={s['id'] for s in clusters};services=[u for u in rt.active_users(c) if u['id'] in allowed['services'] and u['clusterId'] in ids]
    missing=sum(u['originalNode']=='UNKNOWN' or u['verifiedNode']=='UNKNOWN' for u in services)
    duplicates=len(services)-len({u['serviceId'] for u in services})
    coverage=[None,None,0]
    if ids:
        marks=','.join('?' for _ in ids)
        coverage=list(c.execute(f'SELECT MIN(time),MAX(time),COUNT(*) FROM cluster_samples WHERE cluster_id IN ({marks})',tuple(sorted(ids))).fetchone())
    return {'clusterCount':len(ids),'serviceCount':len(services),'nodeMissingCount':missing,'duplicateUserIds':duplicates,
            'coverageStart':coverage[0],'coverageEnd':coverage[1],'sampleCount':coverage[2],
            'intervalMinutes':rt.seed('dashboard')['meta']['intervalMinutes'],
            'qualityBasis':'缺失率统计档案未知节点归属；覆盖时间和采样点数来自授权集群的cluster_samples，不代表外部采集连接。'}
