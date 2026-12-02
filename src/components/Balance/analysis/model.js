import {page,saveAlarm} from '@/services/platform'
export const states=['待确认','处理中','待回访','待关闭','已关闭']
export const levels=['轻度','中度','严重']
export const regions=['晨曦分区','星河分区','远帆分区','流光分区']
export const round=value=>Math.round(value*100)/100
export const stamp=date=>date.toLocaleString('sv-SE')
export function balance(values){if(values.length!==3||values.some(v=>!Number.isFinite(v)||v<0)||Math.max(...values)<=0)return null;return round((Math.max(...values)-Math.min(...values))/Math.max(...values)*100)}
export const mean=values=>values.length?values.reduce((a,b)=>a+b,0)/values.length:null
export function median(values){if(!values.length)return null;const a=[...values].sort((a,b)=>a-b),i=Math.floor(a.length/2);return a.length%2?a[i]:(a[i-1]+a[i])/2}
export function longest(values,lower,upper=Infinity){let n=0,max=0;for(const v of values){n=v!=null&&v>=lower&&v<upper?n+1:0;max=Math.max(max,n)}return max}
// Port of server/balance_analysis.py: same thresholds, with sample counts converted to hours.
export function classify(values,minutes=15){const hours=n=>n*minutes/60,c30=hours(longest(values,30)),c25=hours(longest(values,25,30)),c20=hours(longest(values,20,25)),total=hours(values.filter(v=>v!=null&&v>=20).length);if(c30>=1||c25>=2||c20>=4||total>=6)return '严重';if(c25>=1||c20>=2)return '中度';return '轻度'}
export function samplesFor(record,points=24){
 const block=96/Number(points);if(![24,48,96].includes(Number(points)))return []
 const samples=Array.from({length:Number(points)},(_,i)=>{const subset=record.samples.slice(i*block,(i+1)*block),nodes=[0,1,2].map(j=>{const values=subset.map(s=>s.nodes[j]);return values.every(v=>Number.isFinite(v)&&v>=0)?round(mean(values)):null});return {time:subset[0].time,label:subset[0].time.slice(11,16),nodes,balance:balance(nodes),peak:nodes.every(Number.isFinite)?Math.max(...nodes):null}})
 return samples.map((sample,i)=>{const prior=samples.slice(0,i+1).map(s=>s.balance).filter(v=>v!=null),avg=mean(prior),mid=median(prior);return {...sample,mean:avg==null?null:round(avg),median:mid==null?null:round(mid)}})
}
export function stats(samples){const values=samples.map(s=>s.balance).filter(v=>v!=null),peaks=samples.map(s=>s.peak).filter(Number.isFinite);return {current:samples.at(-1)?.balance??null,max:values.length?Math.max(...values):null,peak:peaks.length?Math.max(...peaks):null,mean:values.length?round(mean(values)):null,median:values.length?round(median(values)):null}}
export function enrich(record,points=24){const series=samplesFor(record,points),s=stats(series);return {...record,series,metrics:s,duration:record.duration??duration(record),risk:record.risk||classify(record.samples.map(p=>p.balance),15)}}
export function duration(record){const observed=record.samples.filter(s=>Number.isFinite(s.balance));return observed.length?round(observed.filter(s=>s.balance>=20).length*.25):null}
export function matchesLinkedUser(record,services,filters){const keys=['serviceId','serviceName','assetId'].filter(key=>filters[key]);return !keys.length||services.some(user=>(record.kind==='pool'?user.poolId===record.poolId:user.clusterId===record.id)&&keys.every(key=>String(user[key]??'').toLowerCase().includes(String(filters[key]).toLowerCase())))}
export function overview(record){const triggered=record.samples.filter(s=>s.balance>=20);return {first:triggered[0]?.time||record.samples[0].time,last:triggered.at(-1)?.time||record.samples.at(-1).time,duration:duration(record),threshold:20,source:triggered.length?'模拟三节点CPU利用率监测规则':'模拟风险观察记录',triggerValue:triggered[0]?.balance??record.samples[0].balance}}
export function load(){return page('balance').records}
export async function persist(rows){return saveAlarm(rows)}
const required=(data,keys)=>keys.every(k=>String(data[k]??'').trim())
function dateError(data,startKey,endKey){const start=new Date(data[startKey]);if(!Number.isFinite(start.getTime())||start.getTime()>Date.now())return '请选择有效且不晚于当前时间的操作时间';if(endKey){const end=new Date(data[endKey]);if(!Number.isFinite(end.getTime())||end<start||end.getTime()>Date.now())return '完成时间须不早于开始时间，且不晚于当前时间'}return ''}
export function transition(record,action,payload,actor){
 if(!actor?.trim())throw new Error('请填写操作人')
 const keys={confirm:[],draft:['method','owner','start','end','description','result','needVisit'],maintain:['method','owner','start','end','description','result','needVisit'],visit:['target','time','method','feedback','solved','advice'],close:['reason','confirmed']}
 payload=Object.fromEntries((keys[action]||[]).map(k=>[k,payload?.[k]??(k==='confirmed'?false:'')]))
 const allowed={confirm:'待确认',draft:'处理中',maintain:'处理中',visit:'待回访',close:'待关闭'}
 if(allowed[action]!==record.status)throw new Error('当前告警状态不允许此操作，请刷新详情')
 const next=JSON.parse(JSON.stringify(record)),before=record.status;let content=''
 if(action==='confirm'){next.status='处理中';next.owner=actor.trim();next.confirmedAt=stamp(new Date());content='已确认告警，进入运维处置'}
 if(action==='draft'||action==='maintain'){
  if(action==='maintain'){
   if(!required(payload,['method','owner','start','end','description','result','needVisit']))throw new Error('请完整填写处置方式、负责人、起止时间、说明、结果及回访要求')
   if(!['已解决','未解决'].includes(payload.result)||!['是','否'].includes(payload.needVisit))throw new Error('处置结果或回访要求不合法')
   const error=dateError(payload,'start','end');if(error)throw new Error(error)
   if(new Date(payload.start)<new Date(record.first))throw new Error('处置开始时间不能早于首次告警')
   next.status=payload.result==='未解决'?'处理中':payload.needVisit==='是'?'待回访':'待关闭';next.eligible=next.status==='待关闭';next.followup=null
  }
  next.maintenance={...payload,submitted:action==='maintain'};if(payload.owner?.trim())next.owner=payload.owner.trim();content=action==='draft'?'保存运维处置草稿':`提交运维处置：${payload.result}；${payload.needVisit==='是'?'需服务回访':'无需回访'}`
 }
 if(action==='visit'){
  if(!required(payload,['target','time','method','feedback','solved','advice']))throw new Error('请完整填写回访对象、时间、方式、反馈、解决情况及后续建议')
  if(!['是','否'].includes(payload.solved))throw new Error('请选择是否解决问题')
  const error=dateError(payload,'time');if(error)throw new Error(error)
  if(new Date(payload.time)<new Date(record.maintenance.end))throw new Error('回访时间不能早于处置完成时间')
  next.followup={...payload};next.status=payload.solved==='是'?'待关闭':'处理中';next.eligible=payload.solved==='是';content=`服务回访：${payload.solved==='是'?'问题已解决':'未解决，退回继续运维'}`
 }
 if(action==='close'){
  if(!record.eligible||record.maintenance?.result!=='已解决'||(record.maintenance?.needVisit==='是'&&record.followup?.solved!=='是'))throw new Error('尚未满足处置及回访关闭条件')
  if(!payload.reason?.trim()||payload.confirmed!==true)throw new Error('请填写关闭原因并勾选关闭确认')
  next.status='已关闭';next.closedAt=stamp(new Date());next.closure={...payload,actor:actor.trim(),time:next.closedAt};content=`关闭告警：${payload.reason}`
 }
 const fingerprint=JSON.stringify({action,payload,actor:actor.trim()});if(record.history.at(-1)?.fingerprint===fingerprint)throw new Error('相同操作已记录，请勿重复提交')
 next.history.push({id:globalThis.crypto.randomUUID(),time:stamp(new Date()),actor:actor.trim(),action,type:({confirm:'确认告警',draft:'保存处置草稿',maintain:'运维处置',visit:'服务回访',close:'关闭告警'})[action],content,before,after:next.status,remark:payload.description||payload.feedback||payload.reason||'',data:{...payload},fingerprint});return next
}
export function exportRecords(rows,points){const cols=[['alarmId','告警编号'],['poolName','资源池名称'],['clusterName','集群名称'],['region','所属区域'],['utilization','当前负载偏斜度(%)'],['max','最大负载偏斜度(%)'],['risk','风险等级'],['first','首次发生时间'],['last','最近发生时间'],['duration','异常累计时长(h)'],['status','告警状态'],['owner','负责人'],['result','处理结果'],['closeReason','关闭原因']];const quote=v=>'"'+String(v??'').replace(/"/g,'""')+'"';const data=rows.map(r=>({...r,...r.metrics,result:r.maintenance?.result||'未处置',closeReason:r.closure?.reason||''}));const text=[cols.map(([,v])=>quote(v)).join(','),...data.map(r=>cols.map(([k])=>quote(r[k])).join(','))].join('\r\n');const url=URL.createObjectURL(new Blob(['\ufeff'+text],{type:'text/csv;charset=utf-8'}));const a=document.createElement('a');a.href=url;a.download=`负载偏斜告警-${points}点.csv`;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
