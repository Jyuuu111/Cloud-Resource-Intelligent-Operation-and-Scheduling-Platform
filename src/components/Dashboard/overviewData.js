import {page} from '@/services/platform'
import {load,enrich} from '@/components/Balance/analysis/model'
import {summarizeZoneRisk} from './riskMap'
const ok=data=>Promise.resolve({code:0,data})
const alarms=()=>load().filter(r=>r.kind==='cluster').map(r=>enrich(r,24))
export function getAreaStatistics(){const s=page('dashboard').summary;return ok({totalCenters:s.centers,totalClusters:s.clusters,totalServices:s.services})}
export function getClusterTypes(){return ok(Object.entries(page('dashboard').clusterTypes).map(([clusterType,count])=>({clusterType,count})))}
export function getRiskStatistics(){const rows=alarms();return ok({total:rows.length,lowRisk:rows.filter(r=>r.risk==='轻度').length,mediumRisk:rows.filter(r=>r.risk==='中度').length,highRisk:rows.filter(r=>r.risk==='严重').length})}
export function getZoneSummary(){return ok(summarizeZoneRisk(load()))}
export function getServiceCategorySummary(){return ok(Object.entries(page('dashboard').usageCategories).map(([serviceCategory,total])=>({serviceCategory,total})))}
export function getServiceTypes(){return ok(page('dashboard').resources)}
export function getLatencyTrend(){const row=alarms().sort((a,b)=>(b.metrics.max||0)-(a.metrics.max||0))[0];if(!row)return ok({});const data={id:row.id,clusterName:row.clusterName},samples=page('dynamic').clusterDay[row.id]||[];row.series.forEach((s,i)=>{data['utilizationBalance'+String(i).padStart(2,'0')]=s.balance;const block=samples.slice(i*4,i*4+4);data['latencyBalance'+String(i).padStart(2,'0')]=block.length?block.reduce((sum,r)=>sum+r.latency_skew_pct,0)/block.length:null});return ok(data)}
