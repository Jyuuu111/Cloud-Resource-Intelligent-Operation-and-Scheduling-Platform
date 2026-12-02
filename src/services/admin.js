import request from '@/api/request'
export const adminGet=async path=>(await request.get('/api/admin'+path))
export const adminPost=async(path,body)=>{const result=await request.post('/api/admin'+path,body);window.dispatchEvent(new Event('admin-data-updated'));return result}
export async function adminExport(filters){const r=await request.post('/api/admin/audit/export',filters,{responseType:'blob'});download(r,'审计日志.csv')}
export function download(blob,name){const url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
export function scopeLabel(scope){if(!scope)return '无授权';return ({ALL:'全部数据',REGIONS:'指定区域',CLUSTERS:'指定集群',SELF:'仅本人/本人负责工单'}[scope.type]||scope.type)+' '+[...(scope.regionIds||[]),...(scope.clusterIds||[])].join('、')}
