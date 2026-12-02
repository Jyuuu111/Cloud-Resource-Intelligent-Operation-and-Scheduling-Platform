"""Whitelisted data contracts; no identities, secrets or generator truth sent."""
import hashlib
import json
import math
from collections import Counter
from datetime import datetime
from flask import g
import authorization as auth
from simulation import runtime as rt, forecasting as fc
from admin_domain import config_rows
from . import profile_groups

SCENES = {'briefing': ('管理简报', 'business:view'), 'cluster': ('集群智能研判', 'risk:view'),
          'plan': ('方案决策解读', 'dynamic:run'), 'profile': ('群体管理建议', 'profile:view')}
VERSION = '2026-11-30-v3'

def scene_snapshot(c,scene,params):
    """Build only evidence-bearing module data, without raw-history scans."""
    from view_api import meta,balance_view,order_scope,service_query
    pages={'balance':{'records':[],'alarms':[]},'workorder':{'orders':[],'counts':[]},'profile':{'records':[]}}
    if scene in ['briefing','cluster']:
        if auth.can(g.principal,'risk:view'):pages['balance']=balance_view(c)
        if auth.can(g.principal,'workorder:view'):
            where,args=order_scope(c)
            pages['workorder']['counts']=[dict(r) for r in c.execute('SELECT o.cluster_id clusterId,o.status,COUNT(*) count FROM work_orders o WHERE '+where+' GROUP BY o.cluster_id,o.status',args)]
    elif scene=='profile':
        f=profile_groups.normalized_filters(params);scope,args=service_query(c,'profile:view',{},True)
        pages['profile']['availableCount']=c.execute('SELECT COUNT(*) FROM services s JOIN service_profiles p ON p.service_id=s.id WHERE '+scope,args).fetchone()[0]
        where,args=service_query(c,'profile:view',f,True)
        rows=c.execute('SELECT s.payload,p.payload profile FROM services s JOIN service_profiles p ON p.service_id=s.id WHERE '+where+' ORDER BY s.id LIMIT 10001',args).fetchall()
        if len(rows)>10000:raise rt.BusinessError('分析范围超过10000个服务，请按集群或群体缩小筛选')
        pages['profile']['records']=[rt.normalize_profile(json.loads(r['payload']),json.loads(r['profile'])) for r in rows]
    return {'revision':rt.revision(c),'meta':meta(c),'pages':pages}

def scope_key(user):
    with rt.connection() as c:
        roles = auth.roles(c)
    boundaries = {code: {k: roles.get(code, {}).get(k) for k in ['scope', 'version', 'status']}
                  for code in user['roles']}
    return hashlib.sha256(rt.j({'id': user['id'], 'scope': user['scope'],
        'roles': boundaries, 'workerId': user.get('workerId'),
        'permissions': sorted(user['permissions'])}).encode()).hexdigest()

def number(value):
    return round(value, 3) if isinstance(value, (int, float)) and math.isfinite(value) else None

class Evidence:
    def __init__(self):
        self.rows, self.entities = [], {}

    def entity(self, alias, ident, label, path, query):
        self.entities[alias] = {'id': ident, 'label': label, 'path': path, 'query': query}

    def add(self, alias, label, value, unit='', source='运行数据库', period=''):
        row = {'id': f'E{len(self.rows)+1:03}', 'entity': alias, 'label': label,
               'value': value, 'unit': unit, 'source': source, 'period': period}
        self.rows.append(row)
        return row['id']

def cluster_facts(c, ev, row, cluster, day, alias, pages):
    ident = row['id']
    ev.entity(alias, ident, cluster['name'], '/balance', {'clusterName': cluster['name']})
    samples = row.get('samples', [])
    values = [s['balance'] for s in samples if number(s.get('balance')) is not None]
    period = day + ' 00:00—23:45'
    ev.add(alias, '当前规则风险等级', row['risk'], source='当前生效风险策略', period=period)
    ev.add(alias, '最大三节点CPU利用率负载偏斜度（96点原始口径）', number(max(values)) if values else None, '%', period=period)
    ev.add(alias, '平均三节点CPU利用率负载偏斜度（96点原始口径）', number(sum(values)/len(values)) if values else None, '%', period=period)
    ev.add(alias, '完整负载偏斜度采样点', len(values), '点', period=period)
    ev.add(alias, '三节点CPU利用率负载偏斜度达到20%的累计时长', number(sum(v >= 20 for v in values)*.25), '小时', period=period)
    metrics = c.execute('SELECT MAX(utilization_pct),MIN(latency_a_ms),MIN(latency_b_ms),MIN(latency_c_ms) FROM cluster_samples WHERE cluster_id=? AND time>=? AND time<?',
        (ident, day, str(datetime.fromisoformat(day) + rt.timedelta(days=1))[:10])).fetchone()
    ev.add(alias, '三节点中最高节点负载率', number(metrics[0]), '%', period=period)
    ev.add(alias, '节点容量超限状态（100%为节点容量边界）',
           '存在节点负载率超100%的观测' if metrics[0] is not None and metrics[0] > 100 else '本窗口未发现节点负载率超100%的观测', period=period)
    ev.add(alias, '集群额定容量', cluster['totalCapacityCpu'], 'vCPU')
    ev.add(alias, '命中规则编号', row.get('matchedRuleIds', []), source='当前生效风险策略')
    alarms = [a for a in pages['balance']['alarms'] if a['clusterId'] == ident]
    orders = [o for o in pages['workorder']['counts'] if o['clusterId'] == ident]
    ev.add(alias, '未关闭告警数', sum(a['status'] != '已关闭' for a in alarms), '条')
    ev.add(alias, '未完成工单数', sum(o['count'] for o in orders if o['status'] not in ['已完成', '已闭环']), '单')
    ev.add(alias, '告警处置状态', dict(Counter(a['status'] for a in alarms)))
    return {'alias': alias, 'region': cluster['region'], 'risk': row['risk'],
            'rule_version': row.get('riskRuleVersion'), 'risk_rule_ids': row.get('matchedRuleIds', [])}

def build(c, scene, params):
    if not isinstance(scene, str) or scene not in SCENES:
        raise rt.BusinessError('不支持该智能分析场景')
    user = auth.require(SCENES[scene][1])
    snapshot = scene_snapshot(c,scene,params)
    pages, meta = snapshot['pages'], snapshot['meta']
    day = meta['asOf']
    ev = Evidence()
    ev.entity('ALL', 'ALL', '当前授权范围', '/', {})
    context = {'task': SCENES[scene][0], 'priority_order': [], 'known_gaps': [
        '全部采样是仿真数据，不能推断为真实云资源状态。',
        '观测截止日期与生成时间不同，报告属于历史窗口分析。',
        '不提供真实故障概率、成本收益及服务中断概率。']}
    cluster_map = {s['id']: s for s in rt.payloads(c, 'clusters')}
    rows = [r for r in pages['balance']['records'] if r['kind'] == 'cluster']
    rank = {'严重': 2, '中度': 1, '轻度': 0}
    rows.sort(key=lambda r: (-rank.get(r['risk'], 0), -max((s.get('balance') or 0 for s in r['samples']), default=0), r['id']))
    if scene == 'profile':
        filters = profile_groups.normalized_filters(params)
        available = pages['profile']['records']
        if not pages['profile'].get('availableCount'):
            raise rt.BusinessError('当前授权范围没有可分析的服务画像', 403)
        if filters['cluster']:
            cluster = next((s for s in cluster_map.values() if s['name'] == filters['cluster']), None)
            if cluster is None: raise rt.BusinessError('画像筛选集群不存在')
            auth.assert_entity(c, user, 'profile:view', 'clusters', cluster['id'])
        members = profile_groups.filter_rows(available, filters)
        if not members: raise rt.BusinessError('当前筛选没有服务画像，请调整筛选后分析')
        context.update(profile_groups.add_evidence(ev, members, filters, day, len({r['clusterId'] for r in members})))
        context['priority_order'] = [group['alias'] for group in context['groups'] if group['count']] or ['ALL']
        context['known_gaps'].extend([
            '连续运行、纳管、可调为演示档案标识；画像人工校验不是运维属性或需求响应授权的认证。',
            '没有服务协议、真实可调容量、重要服务资质和实时运行证据；不能直接调节资源负载或改变保障等级。',
            '群体按当前档案关系汇总，典型日资源负载仍属于历史仿真窗口；缺采样不能当作零资源负载。'])
        context['instruction'] = '分别解释重点保障关注、可调候选与画像复核。每项引用相应群体证据，优先非空群体；空群体只能说明暂无符合条件者。类别与标识不一致是待核对项，不可认定人工修正错误。只能建议核实、查看画像和进入既有容量试算；不生成执行指令、收益或置信概率。'
        object_key = profile_groups.object_key(filters)
    elif scene == 'briefing':
        if not rows:
            raise rt.BusinessError('当前账号没有可供简报分析的集群风险数据', 403)
        ev.add('ALL', '本次覆盖的授权集群数', len(rows), '个')
        ev.add('ALL', '集群风险分布', dict(Counter(r['risk'] for r in rows)))
        status_counts=Counter()
        for o in pages['workorder']['counts']:status_counts[o['status']]+=o['count']
        ev.add('ALL', '授权工单状态分布', dict(status_counts))
        context['clusters'] = [cluster_facts(c, ev, r, cluster_map[r['id']], day, f'T{i+1:03}', pages) for i, r in enumerate(rows)]
        context['priority_order'] = [s['alias'] for s in context['clusters'][:3]]
        context['instruction'] = '覆盖全部授权集群摘要，解释最需关注的集群及处置衔接；不能把没有证据的情况说成已消除风险。'
        object_key = 'ALL'
    elif scene == 'cluster':
        ident = params.get('clusterId')
        auth.assert_entity(c, user, 'risk:view', 'clusters', ident)
        row = next((r for r in rows if r['id'] == ident), None)
        if row is None:
            raise rt.BusinessError('当前集群暂无可分析采样', 404)
        context['cluster'] = cluster_facts(c, ev, row, cluster_map[ident], day, 'T001', pages)
        context['priority_order'] = ['T001']
        context['current_day_samples'] = [{'time': s['time'], 'node_utilization_pct': [number(v) for v in s['nodes']],
            'utilization_skew_pct': number(s.get('balance'))} for s in row['samples']]
        trend = c.execute('SELECT substr(time,1,10),MAX(utilization_skew_pct),MAX(utilization_pct) FROM cluster_samples WHERE cluster_id=? AND time>=? AND time<? GROUP BY substr(time,1,10) ORDER BY 1 DESC LIMIT 14',
                         (ident,str(datetime.fromisoformat(day).date()-rt.timedelta(days=13)),str(datetime.fromisoformat(day).date()+rt.timedelta(days=1)))).fetchall()
        context['daily_trend'] = [{'date': v[0], 'max_utilization_skew_pct': number(v[1]), 'max_utilization_pct': number(v[2])} for v in trend]
        context['instruction'] = '解释该集群异常与处置状态，区分已知事实、可能原因和待核实事项，建议先核实数据与运维条件。'
        object_key = ident
    else:
        run = fc.load_run(c, params.get('runId'))
        auth.assert_entity(c, user, 'dynamic:run', 'clusters', run['target']['id'])
        if run.get('actorId') != user['id'] and 'SYSTEM_ADMIN' not in user['roles']:
            raise rt.BusinessError('不能解读其他服务的预测结果', 403)
        if run.get('source'):
            auth.assert_entity(c, user, 'dynamic:run', 'clusters', run['source']['cluster']['id'])
        ev.entity('PLAN', run['id'], f"{run['input']['type']} · {run['target']['name']}", '/dynamic', {'runId': run['id']})
        f = run['input']
        context['business'] = {k: f.get(k) for k in ['type', 'placement', 'originalNode', 'proposedNode', 'existingLoad', 'requestedLoad', 'commission', 'loadType', 'period']}
        context['model_source'] = run['modelSource']
        context['conditions'] = {k: run['conditions'].get(k) for k in ['model', 'start', 'end', 'horizon']}
        context['priority_order'] = ['PLAN']
        comparison = run['comparison']
        ev.add('PLAN', 'CPU净变动资源负载', run['deltaRated'], 'vCPU', '后端业务情景计算')
        ev.add('PLAN', '预测前最大节点利用率偏斜度', comparison['beforeU'], '%', '后端业务情景计算')
        candidates = []
        if f['placement'] == '单节点' and f['type'] in ['部署', '扩容']:
            recommended = fc.recommend(c, run)
            for candidate in recommended['candidates']:
                m = candidate['result']['comparison']
                candidates.append({'node': candidate['node'], 'feasible': candidate['feasible'],
                    'max_rate_pct': m['maxRate'], 'utilization_skew_pct': m['afterU'],
                    'node_rates_pct': m['afterRates'], 'score': candidate['score']})
                ev.add('PLAN', f"{candidate['node']}节点方案最大负载率", m['maxRate'], '%', '后端容量约束计算')
                ev.add('PLAN', f"{candidate['node']}节点方案节点利用率偏斜度", m['afterU'], '%', '后端业务情景计算')
                ev.add('PLAN', f"{candidate['node']}节点方案容量可行性", candidate['feasible'], source='后端容量约束计算')
            context['backend_recommendation'] = {'node': recommended['best']['node'], 'feasible': recommended['best']['feasible']}
        else:
            ev.add('PLAN', '当前方案最大负载率', comparison['maxRate'], '%', '后端容量约束计算')
            ev.add('PLAN', '当前方案节点利用率偏斜度', comparison['afterU'], '%', '后端业务情景计算')
            context['backend_recommendation'] = {'node': run['node'], 'feasible': comparison['maxRate'] <= 100}
        context['candidates'] = candidates
        context['capacity_constraint_max_pct'] = 100
        context['metric_boundary'] = '节点利用率偏斜度仅用于候选方案比较，不能将时延阈值套用于CPU偏斜，也不能忽略持续时间。只依据后端feasible判断容量可行性。'
        if candidates and len({(v['score'], v['max_rate_pct'], v['utilization_skew_pct']) for v in candidates}) == 1:
            context['tie_break'] = '三节点候选评价数值相同；后端按A/B/C固定顺序打破平局，不能声称A节点有独有的改善优势。'
        context['known_gaps'].extend(['服务申报容量资料不完整；不能认定已获运维接入批准。', '节点利用率偏斜度不是三节点CPU利用率或响应时延负载偏斜度。'])
        context['instruction'] = '解释后端推荐及方案取舍，明确容量约束与复核前提，不更改推荐节点归属，不承诺真实改善或投资收益。'
        object_key = run['id']
    regions = {cluster_map[r['id']]['region'] for r in rows}
    if scene == 'cluster':
        regions = {cluster_map[object_key]['region']}
    elif scene == 'plan':
        regions = {run['target']['region']}
    rules = [r for r in config_rows(c, 'riskRules') if r.get('适用区域') == '全部' or regions.intersection(str(r.get('适用区域', '')).split(','))]
    if scene not in ('plan', 'profile'):
        context['active_risk_rules'] = [{k: r.get(k) for k in ['id', 'version', '下限(%)', '上限(%)', '持续时长(h)', '统计方式', '风险等级', '状态']}
                                        for r in rules if r.get('状态') == '启用']
    packet = {'version': VERSION, 'scene': scene, 'simulation': True, 'observation_as_of': day + ' 23:45:00',
        'timezone': 'Asia/Shanghai', 'dataset_revision': snapshot['revision'],
        'metric_definition': '三节点CPU利用率负载偏斜度=(最大节点CPU利用率-最小节点CPU利用率)/最大节点CPU利用率×100%；按15分钟96点采样。界面24/48点重采样口径可能不同。节点利用率=本节点CPU使用量/本节点vCPU容量×100%，最高利用率取三节点最大值。百分比只能与百分比比较，容量比较必须使用同单位vCPU。风险等级由原始监测与持续时间策略确定，未来情景试算不是实测。',
        'entities': list(ev.entities), 'evidence': ev.rows, 'context': context}
    if scene == 'profile':
        packet['metric_definition'] = '画像分类为既有规则或人工校验结果，不是经校准的置信概率。典型日资源负载统计来自原始96点服务CPU使用量，单位vCPU；同时峰值为同一时刻成员资源负载合计的最大值。不得将资源负载、峰谷差或档案可调标识解释为已认证的可调容量。三类群体可以重叠。'
    return packet, ev.entities, object_key
