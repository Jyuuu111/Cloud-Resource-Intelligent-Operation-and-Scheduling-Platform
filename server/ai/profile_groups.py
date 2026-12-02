"""Scoped portrait cohorts and aggregate-only evidence for management advice."""
import hashlib
import math
from collections import Counter
from simulation import runtime as rt

FILTERS = ('loadType', 'cluster', 'checkStatus', 'search', 'serviceType', 'category', 'group')
LOAD_TYPES = ('关键服务', '弹性任务', '常规服务')
CHECKED = ('已确认', '已修正')
GROUPS = (('protect', 'PROTECT', '重点保障群体'),
          ('adjustable', 'ADJUST', '可调候选群体'),
          ('review', 'REVIEW', '待人工复核画像'))

def finite(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)

def complete_samples(row):
    series = row.get('series96', [])
    return isinstance(series, list) and len(series) == 96 and all(finite(v) for v in series)

def marked(row, key):
    if key == 'continuityRequired':
        value = row.get(key)
        return (value if value is not None else (row.get('attributes') or {}).get(key)) is True
    return row.get(key) is True

def review_reasons(row):
    reasons = []
    if row.get('checkStatus') not in CHECKED: reasons.append('画像尚未人工校验')
    if row.get('currentType') not in LOAD_TYPES: reasons.append('资源负载类别待识别')
    features = row.get('features') or {}
    if not all(finite(features.get(k)) for k in ('avg', 'max', 'cv', 'valleyRatio')): reasons.append('资源负载特征不完整')
    if not complete_samples(row): reasons.append('典型日96点采样不完整')
    if row.get('currentType') == '关键服务' and not marked(row, 'continuityRequired'): reasons.append('敏感类别与连续运行标识待核对')
    if row.get('currentType') == '弹性任务' and not marked(row, 'adjustable'): reasons.append('可调类别与可调标识待核对')
    if row.get('placementMode') == '单节点' and row.get('verifiedNode') not in ('A', 'B', 'C'): reasons.append('单节点服务节点归属待校核')
    return reasons

def matches_group(row, group):
    if group == 'protect': return row.get('currentType') == '关键服务'
    if group == 'adjustable': return row.get('currentType') == '弹性任务'
    if group == 'review': return bool(review_reasons(row))
    return True

def normalized_filters(params):
    result = {}
    for key in FILTERS:
        value = params.get(key, '')
        if not isinstance(value, str) or len(value) > (100 if key in ('cluster', 'search') else 80):
            raise rt.BusinessError('服务画像筛选条件格式无效')
        result[key] = value.strip()
    enums = {'loadType': ('', *LOAD_TYPES, '待识别'), 'checkStatus': ('', '待校验', *CHECKED),
             'group': ('', *(group[0] for group in GROUPS))}
    if any(result[k] not in choices for k, choices in enums.items()):
        raise rt.BusinessError('服务画像筛选条件不受支持')
    return result

def filter_rows(rows, filters):
    fields = {'loadType': 'currentType', 'cluster': 'clusterName', 'checkStatus': 'checkStatus',
              'serviceType': 'serviceType', 'category': 'usageCategory'}
    search = filters.get('search', '').lower()
    return [row for row in rows if all(not filters.get(k) or row.get(field) == filters[k] for k, field in fields.items())
            and (not search or any(search in str(row.get(k, '')).lower() for k in ('serviceId', 'serviceName')))
            and matches_group(row, filters.get('group'))]

def add_evidence(ev, rows, filters, day, cluster_count):
    """No record identities or free text enter the provider packet."""
    ev.entities['ALL'].update(label='当前筛选画像群体', path='/profile', query={k:v for k,v in filters.items() if v})
    ev.add('ALL', '当前筛选画像数', len(rows), '个服务', '授权画像数据库快照')
    ev.add('ALL', '当前筛选覆盖集群数', cluster_count, '个', '授权画像数据库快照')
    def distribution(field, allowed, fallback):
        return dict(Counter(r.get(field) if r.get(field) in allowed else fallback for r in rows))
    ev.add('ALL', '当前资源负载类别分布', distribution('currentType', LOAD_TYPES, '待识别'), source='授权画像数据库快照')
    ev.add('ALL', '人工校验状态分布', distribution('checkStatus', CHECKED, '待校验'), source='授权画像数据库快照')
    ev.add('ALL', '服务类型分布', distribution('serviceType', ('API服务', '批处理', '内部服务', '边缘服务', 'Web服务', '开发服务'), '未分类'), source='授权画像数据库快照')
    context = {'packet_version': 'profile-groups-v1', 'filtered_user_count': len(rows),
               'filter_fields_applied': [k for k,v in filters.items() if v], 'groups': [],
               'group_definitions': {
                   'PROTECT': '当前有效分类为关键服务的保障关注候选；不等于法定重要服务或已批准的服务保障名单。',
                   'ADJUST': '当前有效分类为弹性任务的候选；资料完整度交叉计数只帮助安排人工核对顺序，不是试算准入条件。未满足交叉条件的服务也可使用容量试算；执行调节仍需运维确认、服务同意及容量评估。',
                   'REVIEW': '尚未人工校验、类别待识别、缺采样/特征、类别与档案标识待核对或单节点归属待校核的并集；多个原因可以重叠。'},
               'metric_boundary': '群体按当前数据库成员关系汇总，采样特征来自历史观测日。群体可重叠，服务数不能相加当作总人数；峰谷差和资源负载不是已可调容量。人工校验只确认画像分类，不代表真实运维属性或执行授权。保障关注与可调条件无关，不得因为纳管/可调条件不满足而排除保障关注；待校验也不是排除服务保障的理由。'}
    for key, alias, label in GROUPS:
        members = [r for r in rows if matches_group(r, key)]
        ev.entity(alias, key, label, '/profile', {**{k:v for k,v in filters.items() if v}, 'group': key})
        ev.add(alias, '群体人数', len(members), '个服务', '授权画像数据库快照')
        ev.add(alias, '群体覆盖集群数', len({r['clusterId'] for r in members}), '个', '授权画像数据库快照')
        ev.add(alias, '画像已人工校验人数', sum(r.get('checkStatus') in CHECKED for r in members), '个服务', '画像校验记录')
        if key == 'protect':
            ev.add(alias, '连续运行演示标识人数', sum(marked(r, 'continuityRequired') for r in members), '个服务', '模拟服务档案标识；不等于重要服务资质')
        if key == 'adjustable':
            ev.add(alias, '可调演示标识人数', sum(marked(r, 'adjustable') for r in members), '个服务', '模拟服务档案标识')
            ev.add(alias, '纳管演示标识人数', sum(marked(r, 'controlled') for r in members), '个服务', '模拟服务档案标识')
            ev.add(alias, '已校验且纳管可调并有完整典型日采样的资料较完整人数',
                   sum(r.get('checkStatus') in CHECKED and marked(r, 'controlled') and marked(r, 'adjustable') and complete_samples(r) for r in members),
                   '个服务', '仅用于安排核对顺序；不是试算准入条件或执行许可')
        ev.add(alias, '复核原因计数（同一服务可有多个原因）', dict(Counter(reason for r in members for reason in review_reasons(r))), source='画像数据质量校验')
        sampled = [r for r in members if complete_samples(r)]
        ev.add(alias, '典型日96点采样完整人数', len(sampled), '个服务', '画像series96采样', day)
        if sampled:
            simultaneous = [sum(r['series96'][i] for r in sampled) for i in range(96)]
            peak = max(range(96), key=lambda i: simultaneous[i])
            ev.add(alias, '有完整采样成员的典型日平均资源负载合计', round(sum(simultaneous)/96, 3), 'vCPU', '逐点合计后求平均；不是可调容量', day)
            ev.add(alias, '有完整采样成员的典型日同时峰值资源负载', round(simultaneous[peak], 3), 'vCPU', '逐点合计后取峰值；不是个体最大值之和', day)
            ev.add(alias, '群体典型日同时峰值时刻', f'{peak//4:02}:{peak%4*15:02}', source='画像series96采样', period=day)
        else:
            ev.add(alias, '典型日资源负载统计', None, source='本群体无完整采样，不能视为零资源负载', period=day)
        context['groups'].append({'alias': alias, 'count': len(members), 'sampled_count': len(sampled)})
    return context

def object_key(filters):
    return 'PROFILE-' + hashlib.sha256(rt.j(filters).encode()).hexdigest()[:24]

def scope_summary(evidence):
    """The population denominator is a database fact, never a sum of cohorts."""
    def count(alias, label):
        return next((row['value'] for row in evidence if row['entity']==alias and row['label']==label), 0)
    return (f"当前筛选 {count('ALL','当前筛选画像数')} 个服务、{count('ALL','当前筛选覆盖集群数')} 个集群；"
            f"保障关注 {count('PROTECT','群体人数')} 个服务，可调候选 {count('ADJUST','群体人数')} 个服务，"
            f"待复核 {count('REVIEW','群体人数')} 个服务。群体可重叠，以下为千问分组建议。")
