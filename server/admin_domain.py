"""Persistent administrative configuration on the existing runtime database."""
import copy,json,re,time,uuid
from pathlib import Path
from flask import g,has_request_context
from simulation import runtime as rt
import authorization as auth
MODULES={'riskRules':'risk','dataSources':'data','workorderRules':'workorder-rule','roles':'role','audit':'audit','system':'system'}
SEED=json.loads((Path(__file__).parent/'admin_seed.json').read_text(encoding='utf-8'))
def config_rows(c,module):return [json.loads(r[0]) for r in c.execute('SELECT payload FROM admin_configs WHERE module=? ORDER BY rowid',(module,))]
def put(c,module,row):c.execute('INSERT OR REPLACE INTO admin_configs VALUES (?,?,?)',(module,str(row['id']),rt.j(row)))
def ensure(c):
 if c.execute("SELECT 1 FROM admin_configs WHERE module='models'").fetchone():return
 for code,engine in [('DailyBaseline','previous_day'),('WeeklyBaseline','previous_week')]:
  put(c,'models',{'id':code,'code':code,'name':code,'summary':'前一日同期统计基线' if code=='DailyBaseline' else '前一周同期统计基线','description':'使用已存储历史采样的同期值进行因果预测与回测。','enabled':code=='DailyBaseline','version':1,'updatedAt':rt.now(),'adapter':engine,'params':{'seqLen':96,'predLen':4,'stepMinutes':60,'useNorm':'true','smoothingWindow':3,'confidenceThreshold':.75,'graphMode':'full_balanced','adaptiveTopk':8,'graphResidualFactor':.1,'mageResidualFactor':.05}})
 for module in ['riskRules','dataSources','workorderRules']:
  for old in SEED[module]['rows']:
   r={**old,'id':str(old['id']),'version':1,'updatedAt':rt.now(),'history':[],'适用区域':'全部'}
   if module=='riskRules':
    idx=int(r['id']);r.update({'下限(%)':30 if idx==5 else 25 if idx in [3,4] else 20,'上限(%)':100.001 if idx==5 else 30 if idx in [3,4] else 100.001 if idx==7 else 25,'持续时长(h)':6 if idx==7 else 4 if idx==6 else 2 if idx in [2,4] else 1,'统计方式':'累计' if idx==7 else '连续'})
   if module=='dataSources':r.update({'类型':'SQLite仿真库','状态':'未测试','同步周期':60,'缺失率':'待检查','重复率':'待检查','最后同步':'尚未执行','说明':'本地仿真快照连接；同步为显式模拟读取，不连接外部采集系统。','logs':[]})
   if module=='workorderRules':r.update({'自动创建':'否','处理时限':24,'责任角色':'WORKORDER_HANDLER','审批要求':'是','运维反馈要求':'是','超时提醒':'是','触发条件':'高风险告警确认','说明':'确认告警时按策略模拟触发，不包含外部通知服务。'})
   put(c,module,r)
 c.commit()
def region_allowed(u,row):return u['scope']['type']=='ALL' or row.get('适用区域','全部')=='全部' or all(r in u['scope'].get('regionIds',[]) for r in row.get('适用区域','').split(',') if r)
def editable(c,u,row):
 regions=row.get('适用区域','全部')
 if u['scope']['type']=='ALL':return
 if regions=='全部':raise rt.BusinessError('区域账号不能修改全局配置，请新建适用本区域的策略',403)
 allowed={s['region'] for s in rt.payloads(c,'clusters') if s['id'] in auth.access(c,u,'admin:access')['clusters']}
 if not set(regions.split(','))<=allowed:raise rt.BusinessError('配置区域超出授权范围',403)
def model_config(c):
 ensure(c);return next(r for r in config_rows(c,'models') if r['enabled'])
def validate_model(r):
 p=r.get('params') or {}
 bounds={'seqLen':(24,168),'predLen':(4,24),'stepMinutes':(60,60),'smoothingWindow':(1,24),'confidenceThreshold':(0,1),'adaptiveTopk':(1,64),'graphResidualFactor':(0,1),'mageResidualFactor':(0,1)}
 for key,(lo,hi) in bounds.items():
  try:v=float(p[key])
  except (KeyError,TypeError,ValueError):raise rt.BusinessError('模型参数缺失或格式错误：'+key)
  if not lo<=v<=hi or (key in ['seqLen','predLen','stepMinutes','smoothingWindow','adaptiveTopk'] and int(v)!=v):raise rt.BusinessError('模型参数超出有效范围：'+key)
 if int(p['predLen']) not in [4,8,12,24] or r.get('adapter') not in ['previous_day','previous_week'] or p.get('useNorm') not in ['true','false',True,False] or p.get('graphMode') not in ['full_balanced','adaptive','none']:raise rt.BusinessError('当前适配器只支持4/8/12/24小时、60分钟步长；模型模式无效')

def risk_grade(samples,rules):
 grade='轻度';rank={'轻度':0,'中度':1,'严重':2};matched=[]
 for r in rules:
  if r.get('状态')!='启用':continue
  vals=[s.get('balance') for s in samples];lo=float(r['下限(%)']);hi=float(r['上限(%)']);longest=run=total=0
  for v in vals:
   hit=v is not None and lo<=v<hi;run=run+1 if hit else 0;longest=max(longest,run);total+=int(hit)
  n=total if r['统计方式']=='累计' else longest
  if n*.25>=float(r['持续时长(h)']):
   level={'低风险/观察':'轻度','低风险':'轻度','中风险':'中度','高风险':'严重'}[r['风险等级']];matched.append(str(r['id']))
   if rank[level]>rank[grade]:grade=level
 return grade,matched

def apply_policies(c,snapshot):
 # Also used outside HTTP in reproducible generator tests, before admin schema exists.
 if not c.execute("SELECT 1 FROM sqlite_master WHERE name='admin_configs'").fetchone():return
 ensure(c);pages=snapshot['pages'];rules=config_rows(c,'riskRules');by={}
 for r in pages['balance']['records']:
  applicable=[p for p in rules if p.get('适用区域') in ['全部',r['region']] or r['region'] in p.get('适用区域','').split(',')];r['risk'],r['matchedRuleIds']=risk_grade(r['samples'],applicable);r['riskRuleVersion']=max([p['version'] for p in applicable] or [0]);by[r['id']]=r
 for a in pages['balance']['alarms']:
  r=by[a['clusterId']];a['risk']=r['risk'];a['riskLevel']={'轻度':'low','中度':'medium','严重':'high'}[r['risk']];a['matchedRuleIds']=r['matchedRuleIds']
 for u in pages['dynamic']['riskServices']:u['riskLevel']={'轻度':'低风险','中度':'中风险','严重':'高风险'}[by[u['clusterId']]['risk']]
 cfg=model_config(c);pages['dynamic']['predictionConfig']={'code':cfg['code'],'adapter':cfg['adapter'],'params':cfg['params'],'version':cfg['version'],'simulation':True}

def schema(module):
 cfg=copy.deepcopy(SEED.get(module,{}));cfg.pop('rows',None);cfg.pop('metrics',None);cfg.pop('permissionMatrix',None)
 if module=='riskRules':
  cfg['formFields']=[{'key':'规则名称','label':'规则名称'},{'key':'下限(%)','label':'负载偏斜度下限(%)','type':'number'},{'key':'上限(%)','label':'负载偏斜度上限(%，不含)','type':'number'},{'key':'持续时长(h)','label':'持续或累计时长(h)','type':'number'},{'key':'统计方式','label':'时间统计','options':['连续','累计']},{'key':'风险等级','label':'风险等级','options':['低风险/观察','中风险','高风险']},{'key':'处置方式','label':'处置提示'},{'key':'适用区域','label':'适用区域（逗号分隔，或全部）'},{'key':'说明','label':'规则说明','type':'textarea'}];cfg['rowActions']=['启用','停用','删除','查看告警','变更记录']
 if module=='dataSources':
  cfg['formFields']=[{'key':'数据源','label':'数据源名称'},{'key':'类型','label':'连接器','options':['SQLite仿真库','外部接口（未接入）']},{'key':'同步周期','label':'配置同步周期（分钟）','type':'number'},{'key':'适用区域','label':'适用区域'},{'key':'说明','label':'说明','type':'textarea'}];cfg['rowActions']=['测试连接','立即同步','暂停同步','启用','同步日志','删除','变更记录'];cfg['description']='本地SQLite连接测试执行真实查询；立即同步为明确标识的仿真读取。同步周期仅保存配置，未启动外部采集调度。'
 if module=='workorderRules':
  cfg['formFields']=[{'key':'规则名称','label':'规则名称'},{'key':'风险等级','label':'风险等级','options':['低风险','中风险','高风险']},{'key':'工单类型','label':'工单类型'},{'key':'自动创建','label':'确认告警后模拟触发','options':['是','否']},{'key':'处理时限','label':'处理时限（小时）','type':'number'},{'key':'责任角色','label':'责任角色','options':['WORKORDER_HANDLER','OPS_ADMIN']},{'key':'适用区域','label':'适用区域'},{'key':'审批要求','label':'需要审核','options':['是','否']},{'key':'运维反馈要求','label':'需要运维反馈','options':['是','否']},{'key':'超时提醒','label':'超时提醒配置（无通知接口）','options':['是','否']},{'key':'触发条件','label':'触发条件','options':['高风险告警确认','中风险告警确认','低风险告警确认']},{'key':'说明','label':'说明','type':'textarea'}];cfg['rowActions']=['启用','停用','删除','查看命中','变更记录']
 return cfg

def save(c,module,b,u):
 fields=schema(module)['formFields'];old=next((r for r in config_rows(c,module) if str(r['id'])==str(b.get('id'))),None);r={**(old or {}),**{f['key']:b.get('row',{}).get(f['key'],'') for f in fields}}
 if any(str(r[f['key']]).strip()=='' for f in fields if f['key']!='说明'):raise rt.BusinessError('请填写完整配置字段')
 if any(len(str(r[f['key']]))>2000 for f in fields):raise rt.BusinessError('配置字段过长')
 r['适用区域']=','.join(x.strip() for x in str(r.get('适用区域','')).replace('，',',').split(',') if x.strip())
 editable(c,u,old or r);editable(c,u,r)
 if old and b.get('version')!=old['version']:raise rt.BusinessError('配置版本已变化，请刷新',409)
 if module=='riskRules':
  try:lo,hi,h=float(r['下限(%)']),float(r['上限(%)']),float(r['持续时长(h)'])
  except (ValueError,TypeError):raise rt.BusinessError('阈值和时间须为有效数字')
  if not 0<=lo<hi<=100.001 or not .25<=h<=24 or h*4!=int(h*4) or r['统计方式'] not in ['连续','累计'] or r['风险等级'] not in ['低风险/观察','中风险','高风险']:raise rt.BusinessError('阈值须满足0≤下限<上限≤100.001，时长0.25至24小时并按15分钟递增')
  r['负载偏斜度范围']=f'{lo}% ≤ 负载偏斜度 < {hi}%';r['持续条件']=f"{r['统计方式']} ≥{h}小时"
 if module=='dataSources':
  try:minutes=int(r['同步周期'])
  except (ValueError,TypeError):raise rt.BusinessError('同步周期必须为整数分钟')
  if not 1<=minutes<=10080 or r['类型'] not in ['SQLite仿真库','外部接口（未接入）']:raise rt.BusinessError('同步周期为1至10080分钟')
 if module=='workorderRules':
  try:h=float(r['处理时限'])
  except (TypeError,ValueError):raise rt.BusinessError('处理时限格式错误')
  if not 1<=h<=720 or r['责任角色'] not in ['WORKORDER_HANDLER','OPS_ADMIN'] or any(r[k] not in ['是','否'] for k in ['自动创建','审批要求','运维反馈要求','超时提醒']):raise rt.BusinessError('工单时限或流程要求无效')
 r.update(id=str(b.get('id') or uuid.uuid4()),version=(old or {}).get('version',0)+1,updatedAt=rt.now());r.setdefault('状态','停用' if module!='dataSources' else '未测试');r.setdefault('history',[]);entry={'time':rt.now(),'actor':u['name'],'action':'编辑' if old else '新增','before':{k:old.get(k) for k in r if k!='history'} if old else None,'after':{k:v for k,v in r.items() if k!='history'},'reason':b.get('reason','保存配置')};r['history'].append(entry);put(c,module,r);auth.event(c,module,entry['action'],entry['before'],entry['after'],reason=entry['reason']);return r

def apply_order_policy(c,order,region):
 policies=[p for p in config_rows(c,'workorderRules') if p.get('状态')=='启用' and p.get('适用区域') in ['全部',region] and p.get('工单类型') in [order.get('businessType'),'全部']]
 if not policies:return
 p=policies[-1];order['policyId']=p['id'];order['policyVersion']=p['version'];order['policy']={'id':p['id'],'version':p['version'],'requireApproval':p['审批要求']=='是','requireFeedback':p['运维反馈要求']=='是','responsibleRole':p['责任角色'],'timeoutReminder':p['超时提醒']=='是','simulation':True};order['deadline']=str(__import__('datetime').datetime.fromisoformat(order['createdAt'])+__import__('datetime').timedelta(hours=float(p['处理时限'])))

def trigger_order_policy(c,alarm):
 level={'轻度':'低风险','中度':'中风险','严重':'高风险'}[alarm['risk']]
 policies=[p for p in config_rows(c,'workorderRules') if p.get('状态')=='启用' and p.get('自动创建')=='是' and p.get('适用区域') in ['全部',alarm['region']] and p['风险等级']==level and p['触发条件']==level+'告警确认']
 if not policies:return
 existing=[o for o in rt.payloads(c,'work_orders') if o.get('alarmId')==alarm['id'] and o['status'] not in ['已完成','已闭环']]
 if existing:return
 user=next((u for u in rt.active_users(c) if u['clusterId']==alarm['clusterId']),None)
 if not user:
  auth.event(c,'工单策略','模拟触发未建单',result='失败',reason='集群没有在用服务档案',cluster_ids=[alarm['clusterId']]);return
 p=policies[-1];ident='GD-POLICY-'+uuid.uuid4().hex[:10].upper();h={'time':rt.now(),'actor':'策略服务（仿真）','content':'策略模拟生成工单','result':f"规则{p['id']} v{p['version']}，未下发外部运维系统"};s=next(s for s in rt.payloads(c,'clusters') if s['id']==alarm['clusterId']);sample=c.execute('SELECT cpu_a,cpu_b,cpu_c FROM cluster_samples WHERE cluster_id=? ORDER BY time DESC LIMIT 1',(s['id'],)).fetchone();loads=list(sample) if sample else None
 o={'id':ident,'source':'policy-simulation','policyId':p['id'],'policyVersion':p['version'],'createdBy':getattr(g,'principal',{}).get('id','SYSTEM'),'serviceKey':user['id'],'serviceId':user['serviceId'],'serviceName':user['serviceName'],'clusterId':s['id'],'cluster':s['name'],'alarmId':alarm['id'],'businessType':p['工单类型'],'type':'告警处置','placement':user['placementMode'],'originalNode':user['originalNode'] if user['originalNode'] in rt.NODES else None,'actualNode':None,'estimatedLoad':None,'level':'高' if level=='高风险' else '中','status':'待派单','worker':'','workerId':None,'createdAt':rt.now(),'address':user.get('address','待补充'),'records':[h],'recommendation':None,'loads':loads,'loadRates':[round(abs(v)/s['nodeCapacityCpu'][i]*100,2) for i,v in enumerate(loads)] if loads else None,'attachments':[]}
 apply_order_policy(c,o,alarm['region']);o['policy']={'id':p['id'],'version':p['version'],'requireApproval':p['审批要求']=='是','requireFeedback':p['运维反馈要求']=='是','responsibleRole':p['责任角色'],'timeoutReminder':p['超时提醒']=='是','simulation':True};o['deadline']=str(__import__('datetime').datetime.fromisoformat(o['createdAt'])+__import__('datetime').timedelta(hours=float(p['处理时限'])))
 c.execute('INSERT INTO work_orders VALUES (?,?,?,?,?,?,?,?)',(ident,user['id'],s['id'],None,alarm['id'],o['businessType'],o['status'],rt.j(o)));c.execute('INSERT INTO work_order_history VALUES (?,?,?,?)',(str(uuid.uuid4()),ident,rt.now(),rt.j(h)));auth.event(c,'工单策略','模拟触发建单',after={'orderId':ident,'ruleId':p['id'],'ruleVersion':p['version']},cluster_ids=[s['id']])
