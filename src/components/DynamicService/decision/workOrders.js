import {api,backend,refresh,allowed} from '@/services/platform'
export function readOrders(){return []}
export async function fetchOrders(filters={}){if(!allowed('workorder:view'))return [];const data=await api('/v2/views/workorder?'+new URLSearchParams({limit:200,filters:JSON.stringify(filters)}));return data.pages.workorder.orders}
export async function writeOrder(result,recommendation,associateId=''){const data=await api('/business/order',{runId:result.id,associateId,revision:backend.revision});await refresh('dynamic');const detail=await api('/v2/orders/'+encodeURIComponent(data.id));return {...detail.item,alreadyLinked:data.alreadyLinked}}
