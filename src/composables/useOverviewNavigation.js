import {useRoute,useRouter} from 'vue-router'
import {watch} from 'vue'
export const riskLevels={low:'轻度',medium:'中度',high:'严重'}
export function useOverviewNavigation(){
 const router=useRouter();const go=(path,query={})=>router.push({path,query:{source:'overview',...query}})
 return {go,base:view=>go('/baselib',{view}),risk:level=>go('/balance',level?{riskLevel:level}:{}),orders:query=>go('/workorder',query||{}),category:category=>go('/profile',{view:'category',category}),region:(campus,region)=>go('/balance',{domain:'演示域',campus:campus||'',region:region||''})}
}
// URL 是业务筛选的可恢复入口；控件仍使用各页面原有状态。
export function useRouteQuery(keys,receive){
 const route=useRoute(),router=useRouter()
 watch(()=>route.query,q=>receive(Object.fromEntries(keys.map(k=>[k,typeof q[k]==='string'?q[k]:'']))),{immediate:true})
 return values=>{const next={...route.query};for(const k of [...keys,'source'])delete next[k];for(const k of keys)if(values[k])next[k]=String(values[k]);if(JSON.stringify(next)!==JSON.stringify(route.query))router.replace({query:next})}
}
