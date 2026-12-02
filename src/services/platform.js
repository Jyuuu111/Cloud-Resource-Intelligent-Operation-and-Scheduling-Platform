import {reactive} from 'vue'
export const backend=reactive({ready:false,loading:false,error:'',revision:0,meta:{},pages:{},authorization:{permissions:[]},activeView:'dashboard'})
export const catalog=reactive({clusters:[],services:[],pools:[]})
const states=new Map(),pending=new Map()
let identity='',generation=0
const copy=v=>JSON.parse(JSON.stringify(v))
export async function api(path,body,options={}){
 const controller=new AbortController(),abort=()=>controller.abort(),timeout=setTimeout(abort,60000)
 options.signal?.addEventListener('abort',abort,{once:true})
 try{
  const r=await fetch('/api/platform'+path,{method:body===undefined?'GET':'POST',headers:{'Content-Type':'application/json','X-CloudScope-Response':'minimal'},body:body===undefined?undefined:JSON.stringify(body),signal:controller.signal})
  let data;try{data=await r.json()}catch{throw new Error('后端响应异常，请检查服务是否正常启动')}
  if(!r.ok){const error=new Error(data.message||`请求失败（${r.status}）`);error.status=r.status;throw error}return data
 }catch(e){if(e.name==='AbortError'){if(options.signal?.aborted)throw e;throw new Error('后端请求超时，请稍后重试')}if(e instanceof TypeError)throw new Error('无法连接后端，请启动后端服务后重试');throw e}
 finally{clearTimeout(timeout);options.signal?.removeEventListener('abort',abort)}
}
export function resetPlatform(){generation++;for(const p of pending.values())p.controller.abort();pending.clear();states.clear();identity='';backend.ready=false;backend.loading=false;backend.error='';backend.pages={};backend.meta={};backend.revision=0;backend.authorization={permissions:[]};catalog.clusters.splice(0);catalog.services.splice(0);catalog.pools.splice(0)}
function accept(data){
 if(!data.pages||!Number.isInteger(data.revision))throw new Error('后端数据结构无效')
 const key=JSON.stringify(data.authorization),changed=identity&&identity!==key
 if(changed){backend.pages={};states.clear()}
 identity=key;backend.authorization=data.authorization;Object.assign(backend.pages,data.pages);backend.meta=data.meta;backend.revision=data.revision
 const c=data.catalog||{}
 catalog.clusters.splice(0,catalog.clusters.length,...(c.clusters||[]).map((s,index)=>({...s,index,area:s.region,clusterId:s.id,capacity:s.nodeCapacityCpu})))
 catalog.pools.splice(0,catalog.pools.length,...(c.pools||[]));catalog.services.splice(0,catalog.services.length,...(data.pages.dynamic?.services||[]))
 backend.ready=true;backend.error=''
}
export function page(name){if(!backend.pages[name])throw new Error('当前模块数据尚未加载');return copy(backend.pages[name])}
export async function refresh(view=backend.activeView,options){
 if(typeof view!=='string')view=backend.activeView
 if(options?.activate)backend.activeView=view
 const prior=states.get(view)||{page:1,limit:10,filters:{},cursors:new Map([[1,'']])},state={...prior,...options}
 if(JSON.stringify(prior.filters)!==JSON.stringify(state.filters)||prior.limit!==state.limit)state.cursors=new Map([[1,'']])
 states.set(view,state);pending.get(view)?.controller.abort()
 const controller=new AbortController(),epoch=generation;pending.set(view,{controller});backend.loading=true
 const q=new URLSearchParams({page:state.page,limit:state.limit,filters:JSON.stringify(state.filters)})
 if(state.cursors.has(state.page))q.set('after',state.cursors.get(state.page))
 const path=view==='baselib'?'/v2/services?view=baselib&':'/v2/views/'+view+'?'
 try{
  let data=await api(path+q,undefined,{signal:controller.signal})
  if(state.revision!==undefined&&state.revision!==data.revision){
   state.cursors=new Map([[1,'']])
   if(state.page>1){state.page=1;q.set('page',1);q.set('after','');data=await api(path+q,undefined,{signal:controller.signal})}
  }
  if(epoch!==generation||controller.signal.aborted)return null
  accept(data)
  const p=data.pages[view]?.paging
  state.revision=data.revision
  if(p){state.page=p.page;if(p.nextCursor)state.cursors.set(p.page+1,p.nextCursor)}
  return data
 }catch(e){if(e.name==='AbortError')return null;backend.error=e.message;if(!backend.pages[view])backend.ready=false;throw e}
 finally{if(pending.get(view)?.controller===controller)pending.delete(view);backend.loading=pending.size>0}
}
export async function mutate(path,body){
 const result=await api(path,{...body,revision:backend.revision})
 backend.revision=result.revision;for(const state of states.values())state.cursors=new Map([[1,'']])
 await refresh();return result
}
export async function saveUsers(rows){const old=page('baselib').records,byId=new Map(old.map(r=>[r.id,r]));const keys=['serviceId','serviceName','region','clusterName','placementMode','originalNode','verifiedNode','source','checkStatus','notes','history'];const sig=r=>JSON.stringify(keys.map(k=>r?.[k]));const upserts=rows.filter(r=>!byId.has(r.id)||sig(r)!==sig(byId.get(r.id)));const ids=new Set(rows.map(r=>r.id));await mutate('/services',{upserts,deletedIds:old.filter(r=>!ids.has(r.id)).map(r=>r.id)});return page('baselib').records}
export async function saveProfile(rows){const old=new Map(page('profile').records.map(r=>[r.id,r]));const changed=rows.filter(r=>JSON.stringify(r.history)!==JSON.stringify(old.get(r.id)?.history));if(changed.length!==1)throw new Error('每次请校验一位服务');const r=changed[0];await mutate('/profiles/review',{id:r.id,type:r.currentType,actor:r.reviewer,notes:r.reviewNotes});return page('profile').records}
export async function saveAlarm(rows){const old=new Map(page('balance').records.map(r=>[r.id,r]));const changed=rows.filter(r=>JSON.stringify(r.history)!==JSON.stringify(old.get(r.id)?.history));if(changed.length!==1)throw new Error('每次请处理一条告警');const r=changed[0],h=r.history.at(-1);await mutate('/alarms/action',{id:r.id,action:h.action,data:h.data,actor:h.actor});return page('balance').records}
export function allowed(permission){return backend.authorization.permissions.includes(permission)}
export async function exportPlatform(module,rows,name,options={}){
 const r=await fetch('/api/platform/export',{method:'POST',headers:{'Content-Type':'application/json','X-CloudScope-Response':'minimal'},body:JSON.stringify({...options,module,...(options.filters?{}:{ids:rows.map(r=>r.id)})})})
 if(!r.ok){const data=await r.json();throw new Error(data.message||'导出失败')}
 const url=URL.createObjectURL(await r.blob()),a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)
}
