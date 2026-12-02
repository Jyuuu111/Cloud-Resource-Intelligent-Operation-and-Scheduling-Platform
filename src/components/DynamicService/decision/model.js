import {catalog,api,backend} from '@/services/platform'
export const nodes=['A','B','C']
export const models=[{key:'previous_day',label:'前一日同刻基线'},{key:'previous_week',label:'前一周同刻基线'}]
export const types=['部署','扩容','迁移','下线']
export const round=v=>Math.round((v+Number.EPSILON)*1000)/1000
export const timeLabel=v=>new Date(v).toLocaleString('sv-SE').slice(0,16)
export const clusters=catalog.clusters
export function objectOptions(kind,orders=[]){
 if(kind==='cluster')return clusters.map(s=>({...s,kind}))
 if(kind==='service')return catalog.services.map((u,index)=>({...u,index,name:`${u.serviceId} · ${u.serviceName}`,kind}))
 if(kind==='pool')return catalog.pools.map((l,index)=>({...l,index,clusterId:clusters.find(s=>s.poolId===l.id)?.id,kind}))
 return orders.map((o,index)=>({...o,index,name:`${o.id} · ${o.businessType||o.type}`,kind:'order',clusterId:o.clusterId||clusters.find(s=>s.name===o.cluster)?.id}))
}
export function evaluationOptions(kind,orders=[]){
 if(kind==='all')return [{id:'ALL',name:'全部仿真集群',kind}]
 if(kind==='campus')return [{id:'CAMPUS-DEMO',name:'演示域 · 星云资源园区',kind}]
 if(kind==='zone')return [...new Set(clusters.map(s=>s.area))].map((area,i)=>({id:`ZONE-${i}`,name:`星云资源园区 · ${area}`,kind,area}))
 return objectOptions(kind,orders)
}
export function forecast(c,object){return api('/forecast',{...c,object})}
export function evaluate(b){return api('/evaluate',b)}
export function predictBusiness(form,conditions){return api('/business/predict',{form,conditions,revision:backend.revision})}
export function recommend(result){return api('/business/recommend',{runId:result.id})}
export function defaultBusiness(clusterId=clusters[0]?.id){return {type:'部署',serviceId:'DEMO_NEW_'+globalThis.crypto.randomUUID().slice(0,8),serviceName:'仿真部署服务',clusterId,sourceClusterId:clusters.find(s=>s.id!==clusterId)?.id||'',placement:'单节点',originalNode:'',proposedNode:'A',existingLoad:3,requestedLoad:5,equipment:'在线业务',commission:backend.meta.asOf+'T00:00',loadType:'常规服务',period:4,orderId:''}}
export function validateBusiness(form,c){const target=clusters.find(s=>s.id===form.clusterId);if(!target)throw new Error('请选择所属集群');if(c.kind==='pool'&&target.poolId!==c.objectId)throw new Error('请选择当前资源池下的目标集群');if(c.kind!=='pool'&&c.objectClusterId&&target.id!==c.objectClusterId)throw new Error('业务集群必须与当前预测对象所属集群一致');if(!types.includes(form.type)||!['单节点','多节点分片','多节点副本'].includes(form.placement))throw new Error('业务类型或部署类型无效');for(const key of ['serviceId','serviceName','equipment','commission','loadType'])if(!String(form[key]??'').trim())throw new Error('请补充服务编号、姓名、任务类型、上线时间和资源负载类型');if(!Number.isFinite(Number(form.requestedLoad))||Number(form.requestedLoad)<=0||Number(form.requestedLoad)>1000)throw new Error('预计变动资源负载须大于0且不超过1000 vCPU');if(['扩容','迁移','下线'].includes(form.type)){if(!Number.isFinite(Number(form.existingLoad))||Number(form.existingLoad)<=0)throw new Error('请填写有效的原有资源负载');if(form.placement==='单节点'&&!nodes.includes(form.originalNode))throw new Error('请选择原接入节点归属');if(form.type==='扩容'&&Number(form.requestedLoad)<=Number(form.existingLoad))throw new Error('扩容后资源负载必须大于原有资源负载');if(['迁移','下线'].includes(form.type)&&Number(form.requestedLoad)>Number(form.existingLoad))throw new Error('迁移或下线资源负载不能超过原有资源负载')}
if(form.type==='迁移'&&(!clusters.some(s=>s.id===form.sourceClusterId)||form.sourceClusterId===form.clusterId))throw new Error('迁移须选择不同的原集群和目标集群');if(form.placement==='单节点'&&!nodes.includes(form.proposedNode)&&form.type!=='下线')throw new Error('请选择待评估接入节点归属');if(![4,8,12,24].includes(Number(form.period)))throw new Error('请选择有效的业务预测时段');const on=new Date(form.commission).getTime(),first=new Date(c.end).getTime()+3600000,last=new Date(c.end).getTime()+Number(form.period)*3600000;if(!Number.isFinite(on)||on<first||on>last)throw new Error('上线时间必须位于本次业务预测区间内');return target}
