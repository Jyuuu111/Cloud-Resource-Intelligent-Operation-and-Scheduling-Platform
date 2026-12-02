"""Read-only simulation V2 routes. They do not replace existing production routes."""
import json
import os
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path
from flask import Blueprint, jsonify, request
from .runtime import BusinessError

blueprint=Blueprint('public_demo_v3',__name__,url_prefix='/api/simulation/v2')
DEFAULT=Path(__file__).resolve().parents[2]/'data'/'public_demo_v3'
PAGES={'dashboard','baselib','balance','dynamic','profile','workorder'}
TABLES={'baselib':'services','profile':'service_profiles','balance':'alarms','workorder':'work_orders',
        'clusters':'clusters','pools':'pools','centers':'centers','quality':'quality_cases'}
FILTERS={'clusterId','serviceId','region','campus','risk','status','currentType','placementMode','originalNode','verifiedNode','checkStatus'}

def folder(): return Path(os.environ.get('CLOUDSCOPE_SIMULATION_DIR',DEFAULT)).resolve()
def reply(data,status=200): return jsonify({'code':0 if status==200 else status,'simulationOnly':True,'data':data}),status

def connect():
    db=folder()/'simulation.sqlite3'
    if not db.is_file(): raise FileNotFoundError('尚未生成 demo_data，请先运行生成器')
    c=sqlite3.connect(f'file:{db.as_posix()}?mode=ro',uri=True); c.row_factory=sqlite3.Row
    return c

def paging():
    page=int(request.args.get('page',1)); size=int(request.args.get('pageSize',20))
    if not 1<=page<=1000000 or not 1<=size<=1000: raise ValueError('page>=1，pageSize 范围 1～1000')
    return page,size

@blueprint.errorhandler(FileNotFoundError)
def missing(error): return reply({'message':str(error)},503)

@blueprint.errorhandler(BusinessError)
def forbidden(error):return jsonify({'message':str(error),'code':error.status}),error.status

@blueprint.errorhandler(ValueError)
def invalid(error): return reply({'message':str(error)},400)

@blueprint.route('/manifest',methods=['GET'])
def manifest():
    path=folder()/'manifest.json'
    if not path.is_file(): raise FileNotFoundError('尚未生成 demo_data')
    return reply(json.loads(path.read_text(encoding='utf-8')))

@blueprint.route('/snapshots/<view>',methods=['GET'])
def snapshot(view):
    if view not in PAGES: return reply({'message':'没有该页面的数据契约'},404)
    path=folder()/'pages'/f'{view}.json'
    if not path.is_file(): raise FileNotFoundError('页面快照尚未生成')
    return reply(json.loads(path.read_text(encoding='utf-8')))

@blueprint.route('/records/<view>',methods=['GET'])
def records(view):
    if view not in TABLES: return reply({'message':'不支持的记录类型'},404)
    page,size=paging(); table=TABLES[view]; conditions=[]; params=[]
    for key in sorted(FILTERS):
        value=request.args.get(key)
        if value:
            conditions.append(f"json_extract(payload,'$.{key}')=?"); params.append(value)
    search=request.args.get('search','').strip()
    if search:
        conditions.append("(json_extract(payload,'$.serviceId') LIKE ? OR json_extract(payload,'$.serviceName') LIKE ? OR json_extract(payload,'$.name') LIKE ? OR json_extract(payload,'$.clusterName') LIKE ?)")
        params.extend(['%'+search+'%']*4)
    where=' WHERE '+' AND '.join(conditions) if conditions else ''
    with closing(connect()) as c:
        total=c.execute(f'SELECT count(*) FROM {table}'+where,params).fetchone()[0]
        rows=c.execute(f'SELECT payload FROM {table}'+where+' ORDER BY 1 LIMIT ? OFFSET ?',params+[size,(page-1)*size]).fetchall()
    return reply({'records':[json.loads(r[0]) for r in rows],'total':total,'page':page,'pageSize':size})

@blueprint.route('/samples/<kind>/<entity_id>',methods=['GET'])
def samples(kind,entity_id):
    configs={'services':('service_samples','service_id','services'),'clusters':('cluster_samples','cluster_id','clusters'),'pools':('pool_samples','pool_id','pools')}
    if kind not in configs: return reply({'message':'不支持的采样对象'},404)
    table,key,entity=configs[kind]; page,size=paging(); conditions=[f'{key}=?']; params=[entity_id]; times={}
    for name,operator in [('start','>='),('end','<=')]:
        text=request.args.get(name)
        if text:
            times[name]=datetime.fromisoformat(text).isoformat(sep=' ')
            conditions.append(f'time {operator} ?'); params.append(times[name])
    if times.get('start','')>times.get('end','9999'): raise ValueError('开始时间不能晚于结束时间')
    where=' WHERE '+' AND '.join(conditions)
    with closing(connect()) as c:
        if not c.execute(f'SELECT 1 FROM {entity} WHERE id=?',(entity_id,)).fetchone(): return reply({'message':'对象不存在'},404)
        count=c.execute('SELECT count(*) FROM '+table+where,params).fetchone()[0]
        values=c.execute('SELECT * FROM '+table+where+' ORDER BY time LIMIT ? OFFSET ?',params+[size,(page-1)*size]).fetchall()
    return reply({'records':[dict(r) for r in values],'total':count,'page':page,'pageSize':size,'intervalMinutes':15})
