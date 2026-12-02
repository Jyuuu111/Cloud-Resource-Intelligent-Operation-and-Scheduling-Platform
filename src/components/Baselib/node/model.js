import {page,saveUsers,catalog} from '@/services/platform'
export const placementModes = ['单节点', '多节点分片', '多节点副本']
export const statuses = ['已校核', '待校核', '校核异常']
export const nodes = [{value:'A',label:'A 节点'},{value:'B',label:'B 节点'},{value:'C',label:'C 节点'},{value:'NA',label:'不适用'},{value:'UNKNOWN',label:'未识别'}]
export const fields = [ ['serviceId','服务编号'],['serviceName','服务名称'],['region','所属区域'],['clusterName','集群名称'],['placementMode','部署类型'],['originalNode','原始接入节点归属'],['verifiedNode','校核后节点归属'],['source','数据来源'],['checkStatus','校核状态'],['updatedAt','最近更新时间'],['notes','备注'] ]
export const nodeLabel = value => nodes.find(p=>p.value===value)?.label || String(value || '未识别')
export const now = () => new Date().toLocaleString('sv-SE')
export const blank = () => ({serviceId:'',serviceName:'',region:'',clusterName:'',placementMode:'单节点',originalNode:'UNKNOWN',verifiedNode:'UNKNOWN',source:'人工录入',checkStatus:'待校核',notes:''})
export function validateRecord(row, records=[], excludeId=null, strictConflict=false) {
 const errors=[]
 if(catalog.clusters.length){const cluster=catalog.clusters.find(s=>s.name===row.clusterName);if(!cluster)errors.push('请选择系统中已存在的集群');else if(row.region!==cluster.region)errors.push('所属区域必须与集群一致')}
 for(const [key,label] of fields.slice(0,9)) if(!String(row[key]??'').trim()) errors.push(`${label}不能为空`)
 if(row.serviceId && !/^[\w-]{1,64}$/.test(row.serviceId)) errors.push('服务编号仅允许字母、数字、下划线和连字符，最多64位')
 if(records.some(r=>r.serviceId===row.serviceId&&r.id!==excludeId)) errors.push('服务编号重复')
 if(!placementModes.includes(row.placementMode)) errors.push('部署类型不合法')
 if(!statuses.includes(row.checkStatus)) errors.push('校核状态不合法')
 for(const key of ['originalNode','verifiedNode']) if(!nodes.some(p=>p.value===row[key])) errors.push(`${key==='originalNode'?'原始':'校核后'}节点归属值不合法`)
 for(const key of ['originalNode','verifiedNode']) {
  const p=row[key], conflict=row.placementMode==='单节点'?p==='NA':['A','B','C'].includes(p)
  if(conflict&&(strictConflict||row.checkStatus!=='校核异常')) errors.push(`${key==='originalNode'?'原始':'校核后'}节点归属与部署类型冲突，请修正或标记为校核异常`)
 }
 if(row.checkStatus==='已校核' && (row.placementMode==='单节点'?!['A','B','C'].includes(row.verifiedNode):row.verifiedNode!=='NA')) errors.push('已校核记录必须确认适用节点归属；单节点选 A/B/C，三节点选不适用')
 if(String(row.notes||'').length>2000) errors.push('备注最多2000字')
 for(const [key,label] of fields.slice(1,9)) if(String(row[key]||'').length>120) errors.push(`${label}最多120字`)
 return [...new Set(errors)]
}
export function changedRecord(before, data, type, actor='演示操作员', remark='') {
 const row={...before,...data,id:before?.id || globalThis.crypto.randomUUID(),updatedAt:now()}
 const changes=fields.filter(([key])=>key!=='updatedAt'&&String(before?.[key]??'')!==String(row[key]??'')).map(([key,label])=>({field:label,before:before?.[key]??'—',after:row[key]??'—',key}))
 const record={time:row.updatedAt,type,actor:actor.trim()||'演示操作员',remark,changes:changes.length?changes:[{field:'校核状态',before:before?.checkStatus||'—',after:row.checkStatus,key:'checkStatus'}]}
 row.history=[...(before?.history||[]),record]
 return row
}
export function loadRecords(){return page('baselib').records}
export async function storeRecords(rows){return saveUsers(rows)}
export const missingNode = row => row.originalNode==='UNKNOWN'||row.verifiedNode==='UNKNOWN'
export function downloadCsv(name,rows,columns=fields){
 const quote=value=>'"'+String(value??'').replace(/"/g,'""')+'"'
 const text=[columns.map(([,label])=>quote(label)).join(','),...rows.map(row=>columns.map(([key])=>quote(key==='originalNode'||key==='verifiedNode'?nodeLabel(row[key]):row[key])).join(','))].join('\r\n')
 const url=URL.createObjectURL(new Blob(['\ufeff'+text],{type:'text/csv;charset=utf-8'}));const a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)
}
// RFC4180 quoted fields, escaped quotes and embedded line breaks; no spreadsheet dependency.
export function parseCsv(text){
 const rows=[];let row=[],cell='',quoted=false,closed=false;text=text.replace(/^\uFEFF/,'')
 for(let i=0;i<text.length;i++){
  const ch=text[i]
  if(quoted){if(ch==='"'){if(text[i+1]==='"'){cell+='"';i++}else{quoted=false;closed=true}}else cell+=ch;continue}
  if(closed&&ch!==','&&ch!=='\r'&&ch!=='\n')throw new Error('CSV 引号结束后存在非法字符')
  if(ch==='"'){if(cell||closed)throw new Error('CSV 引号格式错误');quoted=true}
  else if(ch===','){row.push(cell);cell='';closed=false}
  else if(ch==='\r'||ch==='\n'){if(ch==='\r'&&text[i+1]==='\n')i++;row.push(cell);if(row.some(v=>v!==''))rows.push(row);row=[];cell='';closed=false}
  else cell+=ch
 }
 if(quoted)throw new Error('CSV 引号未闭合')
 row.push(cell);if(row.some(v=>v!==''))rows.push(row)
 return rows
}
export function previewImport(text,records){
 const csv=parseCsv(text);if(csv.length<2)throw new Error('文件须包含表头和至少一条数据')
 const header=csv[0].map(v=>v.trim()), required=fields.slice(0,9)
 if(new Set(header).size!==header.length)throw new Error('CSV 表头重复')
 for(const [,label]of required)if(!header.includes(label))throw new Error(`缺少列：${label}`)
 const nodeMap={'A节点':'A','B节点':'B','C节点':'C','A':'A','B':'B','C':'C','不适用':'NA','NA':'NA','未识别':'UNKNOWN','UNKNOWN':'UNKNOWN','不适用/未识别':'UNKNOWN'}
 const draft=csv.slice(1).map((cells,i)=>{
  const record=blank();for(const [key,label]of fields){const index=header.indexOf(label);if(index>=0)record[key]=(cells[index]||'').trim()}
  for(const key of ['originalNode','verifiedNode'])record[key]=nodeMap[record[key].replace(/\s/g,'')]||record[key]
  const errors=validateRecord(record,records,null,true)
  if(cells.length!==header.length)errors.push('列数与表头不一致')
  return {line:i+2,record,errors}
 })
 const counts=new Map();for(const item of draft)counts.set(item.record.serviceId,(counts.get(item.record.serviceId)||0)+1)
 for(const item of draft)if(counts.get(item.record.serviceId)>1)item.errors.push('文件内服务编号重复')
 return draft
}
