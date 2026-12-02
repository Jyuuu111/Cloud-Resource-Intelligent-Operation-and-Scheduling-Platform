"""Persisted reports with explicit authentication and scoped evidence validation."""
import hashlib
import json
import re
import time
import uuid
from datetime import datetime, timedelta
from decimal import Decimal
from flask import g
import authorization as auth
from simulation import runtime as rt
from . import evidence, provider, profile_groups

def ensure(c):
    c.execute('''CREATE TABLE IF NOT EXISTS ai_reports(
        id TEXT PRIMARY KEY,owner_id TEXT NOT NULL,scope_hash TEXT NOT NULL,
        scene TEXT NOT NULL,object_key TEXT NOT NULL,source_hash TEXT NOT NULL,
        status TEXT NOT NULL,created_at TEXT NOT NULL,finished_at TEXT,
        model TEXT NOT NULL,payload TEXT NOT NULL)''')
    c.execute('CREATE INDEX IF NOT EXISTS ai_reports_lookup ON ai_reports(owner_id,scene,object_key,created_at)')
    c.commit()

def text(value, limit):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise rt.BusinessError('千问结论字段不完整或过长，请重试', 502)
    return value.strip()

def validate(result, packet, entities):
    if not isinstance(result, dict):
        raise rt.BusinessError('千问未返回有效结论对象', 502)
    summary = text(result.get('summary'), 400)
    cards = result.get('findings')
    if not isinstance(cards, list) or not 1 <= len(cards) <= 3:
        raise rt.BusinessError('千问结论数量异常，请重试', 502)
    by_id = {r['id']: r for r in packet['evidence']}
    validated, narratives = [], [summary]
    for card in cards:
        if not isinstance(card, dict):
            raise rt.BusinessError('千问结论卡片格式异常', 502)
        refs, entity_refs = card.get('evidence_ids'), card.get('entity_refs')
        if not isinstance(refs, list) or not 1 <= len(refs) <= 12 or any(not isinstance(v, str) or v not in by_id for v in refs):
            raise rt.BusinessError('千问引用了不存在的证据，本次结论未采用', 502)
        if not isinstance(entity_refs, list) or not 1 <= len(entity_refs) <= 5 or any(not isinstance(v, str) or v not in entities for v in entity_refs):
            raise rt.BusinessError('千问引用了无效业务对象，本次结论未采用', 502)
        if any(by_id[v]['entity'] not in entity_refs for v in refs):
            raise rt.BusinessError('千问结论的对象与引用证据不一致，请重试', 502)
        item = {k: text(card.get(k), limit) for k, limit in [
            ('title', 100), ('interpretation', 600), ('recommendation', 600), ('limitation', 400)]}
        narratives.extend(item.values())
        item.update(evidence_ids=list(dict.fromkeys(refs)), entity_refs=list(dict.fromkeys(entity_refs)))
        validated.append(item)
    limitations = result.get('limitations')
    if not isinstance(limitations, list) or not 1 <= len(limitations) <= 5:
        raise rt.BusinessError('千问未给出数据局限说明，请重试', 502)
    limitations = [text(v, 500) for v in limitations]
    narratives.extend(limitations)
    if packet.get('scene') == 'profile':
        narrative = '\n'.join(narratives)
        forbidden = [r'(?:仅|只有|仅限|只允许)[^。；\n]{0,50}(?:进入|开展|进行)[^。；\n]{0,10}(?:试算|容量分析)',
                     r'(?:不得|不能|禁止)[^。；\n]{0,18}(?:纳入|列入)[^。；\n]{0,12}(?:保障|保障)']
        if any(re.search(pattern, narrative) for pattern in forbidden):
            raise rt.BusinessError('群体建议不应限制试算准入或排除服务保障，本次结论未采用，请重试', 502)
    pattern = r'(?<![A-Za-z0-9])\d+(?:\.\d+)?'
    allowed = {Decimal(v) for v in re.findall(pattern, rt.j(packet))}
    if any(Decimal(v) not in allowed for v in re.findall(pattern, '\n'.join(narratives))):
        raise rt.BusinessError('千问结论包含证据之外的数值，本次结论未采用，请重试', 502)
    return {'summary': summary, 'findings': validated, 'limitations': limitations}

def context(scene, params):
    auth.require('business:view')
    with rt.connection() as c:
        ensure(c)
        c.execute('BEGIN')
        packet, entities, obj = evidence.build(c, scene, params)
    config = provider.settings()
    fingerprint = hashlib.sha256(rt.j({'packet': packet, 'provider': config, 'scope': evidence.scope_key(g.principal)}).encode()).hexdigest()
    return packet, entities, obj, fingerprint, config

def public(row, current_hash, cached=False):
    data = json.loads(row['payload'])
    if row['scene'] == 'profile' and data.get('result'):
        data['result']['summary'] = profile_groups.scope_summary(data['evidence'])
        data['summarySource'] = 'database'
    if row['scene'] == 'plan':
        data['notice'] = '基于后端小时同期基线与业务资源负载情景计算，不代表实时云资源状态；候选方案与容量约束以原业务计算为准，建议须经人工复核。'
    data.update(id=row['id'], scene=row['scene'], status=row['status'], generatedAt=row['created_at'],
        finishedAt=row['finished_at'], model=row['model'], cached=cached, stale=row['source_hash'] != current_hash,
        provider='阿里百炼 · 千问')
    return data

def latest(scene, params):
    _, _, obj, fingerprint, config = context(scene, params)
    with rt.connection() as c:
        row = c.execute('SELECT * FROM ai_reports WHERE owner_id=? AND scope_hash=? AND scene=? AND object_key=? ORDER BY created_at DESC,rowid DESC LIMIT 1',
            (g.principal['id'], evidence.scope_key(g.principal), scene, obj)).fetchone()
    return {'report': public(row, fingerprint, True) if row else None,
            'configured': provider.configured(), 'model': config['model']}

def get_report(ident):
    user = auth.require('business:view')
    with rt.connection() as c:
        ensure(c)
        row = c.execute('SELECT * FROM ai_reports WHERE id=? AND owner_id=?', (ident, user['id'])).fetchone()
    if not row or row['scope_hash'] != evidence.scope_key(user):
        raise rt.BusinessError('报告不存在或不在当前授权范围', 404)
    payload = json.loads(row['payload'])
    _, _, _, fingerprint, _ = context(row['scene'], payload['request'])
    return public(row, fingerprint)

def create(scene, params, force=False):
    packet, entities, obj, fingerprint, config = context(scene, params)
    if not provider.configured():
        raise rt.BusinessError('AI 助手尚未启用，请配置后端 DASHSCOPE_API_KEY 环境变量', 503)
    now, ident = rt.now(), 'AI-' + uuid.uuid4().hex
    request_data = profile_groups.normalized_filters(params) if scene == 'profile' else {k: params[k] for k in ['clusterId', 'runId'] if k in params}
    payload = {'request': request_data, 'observationAsOf': packet['observation_as_of'],
        'dataRevision': packet['dataset_revision'], 'simulation': True,
        'entities': entities, 'evidence': packet['evidence'], 'error': '',
        'notice': '基于仿真历史观测生成；运行指标使用原始96点口径，与页面24/48点重采样可能不同。建议须经人工复核，不代表当前实时云资源状态。'}
    if scene == 'profile':
        payload['notice'] = '范围摘要由数据库统计，分组解读由千问生成。仅分析当前筛选和授权范围；分类校验及连续运行、纳管、可调演示标识不等于重要服务认定、运维可调容量或执行许可。群体可重叠，建议须人工复核。'
    with rt.LOCK, rt.connection() as c:
        c.execute('BEGIN IMMEDIATE')
        rows = c.execute('SELECT * FROM ai_reports WHERE owner_id=? AND scope_hash=? AND scene=? AND object_key=? ORDER BY created_at DESC,rowid DESC LIMIT 8',
            (g.principal['id'], evidence.scope_key(g.principal), scene, obj)).fetchall()
        cutoff = (datetime.fromisoformat(now) - timedelta(hours=24)).isoformat(' ')
        for row in rows:
            if row['source_hash'] == fingerprint and row['created_at'] > cutoff:
                if row['status'] == 'completed' and not force:
                    return public(row, fingerprint, True)
                age = (datetime.fromisoformat(now) - datetime.fromisoformat(row['created_at'])).total_seconds()
                if row['status'] == 'generating' and age < 120:
                    raise rt.BusinessError('该对象的分析正在生成，请稍后查看', 409)
                if force and age < 15:
                    raise rt.BusinessError('刚刚已生成分析，请稍后再重新分析', 429)
        minute = (datetime.fromisoformat(now) - timedelta(minutes=5)).isoformat(' ')
        if c.execute('SELECT COUNT(*) FROM ai_reports WHERE owner_id=? AND created_at>?', (g.principal['id'], minute)).fetchone()[0] >= 10:
            raise rt.BusinessError('分析请求较频繁，请稍后再试', 429)
        c.execute('INSERT INTO ai_reports VALUES(?,?,?,?,?,?,?,?,?,?,?)',
            (ident, g.principal['id'], evidence.scope_key(g.principal), scene, obj, fingerprint,
             'generating', now, None, config['model'], rt.j(payload)))
        c.commit()
    started = time.monotonic()
    try:
        result, usage, provider_id = provider.generate(packet)
        payload['result'] = validate(result, packet, entities)
        if scene == 'profile':
            payload['result']['summary'] = profile_groups.scope_summary(packet['evidence'])
            payload['summarySource'] = 'database'
        payload.update(usage=usage, elapsedMs=round((time.monotonic()-started)*1000), providerRequestId=provider_id)
        status = 'completed'
    except Exception as error:
        payload['error'] = str(error) if isinstance(error, rt.BusinessError) else '智能分析处理失败，请重试'
        payload['elapsedMs'] = round((time.monotonic()-started)*1000)
        status = 'failed'
    with rt.connection() as c:
        c.execute('UPDATE ai_reports SET status=?,finished_at=?,payload=? WHERE id=?', (status, rt.now(), rt.j(payload), ident))
        c.commit()
        row = c.execute('SELECT * FROM ai_reports WHERE id=?', (ident,)).fetchone()
    return public(row, fingerprint)
