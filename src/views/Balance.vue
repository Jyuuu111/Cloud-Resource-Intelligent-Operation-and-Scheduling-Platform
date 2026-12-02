<template>
<header><TopNav /></header>
<main class="latency_a_ms-page">
 <div class="latency_a_ms-page-head"><div><h2>三节点负载偏斜分析</h2><p>统一采样分析与告警处置闭环 <span>后端仿真 · 数据日期 2025-01-18</span></p></div><div class="latency_a_ms-state-summary"><span v-for="status in states" :key="status">{{ status }} <b>{{ viewRows.filter(r=>r.status===status).length }}</b></span></div></div>
 <p v-if="loadError" role="alert" class="latency_a_ms-error">{{ loadError }} <button @click="reload">重新加载</button></p><p v-if="notice" role="status" class="latency_a_ms-message">{{ notice }}<button aria-label="关闭提示" @click="notice=''">×</button></p>
 <Statspanel :rows="riskRows" :counts="backend.pages.balance?.serviceCounts" :kind="filters.kind" :active="filters.risk" @filter="riskFilter" />
 <AiInsight scene="cluster" title="集群智能研判" :context="{clusterId:analysis?.id}" :disabled="!analysis||analysis.kind!=='cluster'" hint="在统计分析对象中选择一个集群，即可生成智能研判。" :description="analysis ? '当前对象：'+analysis.clusterName+'；关联异常采样、风险规则及工单处置，生成可追溯的研判建议。' : '请选择分析集群。'" />
 <section class="latency_a_ms-panel latency_a_ms-analysis"><div class="latency_a_ms-panel-head"><h3>统计指标与趋势分析</h3><div class="latency_a_ms-analysis-controls"><label>分析对象<select :value="analysis?.id || ''" :disabled="!filtered.length" aria-label="分析对象" @change="analysisId=$event.target.value"><option v-for="r in filtered" :key="r.id" :value="r.id">{{ r.kind==='pool'?r.poolName:r.clusterName }}</option></select></label><label>指标<select v-model="metric" aria-label="趋势指标"><option value="balance">三节点负载偏斜度</option><option value="peak">尖峰值</option><option value="mean">均值</option><option value="median">中位数</option></select></label><label>采样粒度<select v-model.number="points" aria-label="采样粒度"><option :value="24">24点</option><option :value="48">48点</option><option :value="96">96点</option></select></label></div></div>
 <div class="latency_a_ms-metrics"><div v-for="item in metricCards" :key="item.label"><span>{{ item.label }}</span><strong>{{ format(item.value) }} <small>{{ item.unit }}</small></strong><p>{{ item.hint }}</p></div></div><p class="latency_a_ms-method">24/48点由同一份96点三节点CPU利用率分段均值重采样，再计算负载偏斜度；时间均值、中位数基于当前对象的负载偏斜度序列。均值 / 中位数曲线为截至各时点的负载偏斜度累计统计（%），末点与指标卡一致；尖峰曲线为每时点最大节点CPU利用率（%），卡片显示全天峰值。</p>
 <div class="latency_a_ms-chart-grid"><section><h4>近24小时{{ metricNames[metric] }}趋势 <small>{{ points }} 个采样点</small></h4><div class="latency_a_ms-chart"><NodeLatencyChart :samples="analysis?.series || []" :metric="metric" /></div></section><section><h4>各分区负载偏斜度 <small>点击分区下钻集群</small></h4><div class="latency_a_ms-chart"><Barchart :rows="clusterChartRows" /></div></section><section><h4>各分区风险等级占比 <small>当前筛选范围</small></h4><div class="latency_a_ms-chart"><ZoneBalanceChart :rows="filtered" /></div></section></div>
 <button class="latency_a_ms-more-charts" @click="showMoreCharts=!showMoreCharts">{{ showMoreCharts ? '收起三节点对比与服务类型图表' : '展开三节点对比与服务类型图表（3 项）' }} {{ showMoreCharts ? '⌃' : '⌄' }}</button>
 <div v-if="showMoreCharts" class="latency_a_ms-chart-grid latency_a_ms-secondary-charts"><section><h4>三节点平衡参考 <small>等利用率参考</small></h4><div class="latency_a_ms-chart"><threenode /></div></section><section><h4>服务类型分析 <small>关联集群演示分类</small></h4><div class="latency_a_ms-chart"><ServiceTypeAnalysis :rows="clusterChartRows" /></div></section><section><h4>选中对象三节点负载偏斜 <small>偏斜峰值时点 · CPU 利用率对比</small></h4><div class="latency_a_ms-chart"><threeNodeBalanced :nodes="peakNodes" /></div></section></div>
 </section>
 <RiskServiceDetail :rows="paged" :total="filtered.length" :page="page" :pages="pages" :page-size="pageSize" :filters="filters" :selected="selected" :error="queryError" @query="query" @reset="reset" @detail="selectedId=$event" @analyze="analyze" @page="page=$event" @page-size="changeSize" @export="exportRows(filtered)" @export-selected="exportRows(filtered.filter(r=>selected.includes(r.id)))" @select="select" @select-all="selectAll" />
 <AlarmDetailModal v-if="selectedRecord" :key="selectedRecord.id" :record="selectedRecord" :initial-points="points" @close="selectedId=null" @action="handleAction" />
</main>
</template>
<script setup>
import {backend,exportPlatform,refresh} from '@/services/platform'
import {ref,computed,watch} from 'vue'
import {useRouteQuery,riskLevels} from '@/composables/useOverviewNavigation'
import TopNav from '@/components/TopNav.vue'
import AiInsight from '@/components/ai/AiInsight.vue'
import Statspanel from '@/components/Balance/Statspanel.vue'
import RiskServiceDetail from '@/components/Balance/RiskServiceDetail.vue'
import NodeLatencyChart from '@/components/Balance/NodeLatencyChart.vue'
import Barchart from '@/components/Balance/Barchart.vue'
import threeNodeBalanced from '@/components/Balance/threeNodeBalanced.vue'
import threenode from '@/components/Balance/threenode.vue'
import ServiceTypeAnalysis from '@/components/Balance/ServiceTypeAnalysis.vue'
import ZoneBalanceChart from '@/components/Balance/ZoneBalanceChart.vue'
import AlarmDetailModal from '@/components/Balance/analysis/AlarmDetailModal.vue'
import {load,persist,enrich,stats,states,transition,} from '@/components/Balance/analysis/model'
const records=ref([]),loadError=ref(''),notice=ref('')
function reload(){try{records.value=load();loadError.value=''}catch(error){loadError.value=error.message}}reload()
watch(()=>backend.pages.balance,reload)
const showMoreCharts=ref(false)
const points=ref(24),metric=ref('balance'),analysisId=ref(''),selectedId=ref(null),page=ref(1),pageSize=ref(8),selected=ref([]),queryError=ref('')
const empty=()=>({kind:'cluster',domain:'',campus:'',region:'',risk:'',status:'',search:'',clusterName:'',ruleId:'',serviceId:'',serviceName:'',assetId:'',start:'',end:''})
const filters=ref(empty()),metricNames={balance:'三节点负载偏斜度',peak:'三节点CPU利用率尖峰值',mean:'负载偏斜度累计均值',median:'负载偏斜度累计中位数'}
const enriched=computed(()=>records.value.map(row=>enrich(row,points.value))),viewRows=computed(()=>enriched.value.filter(row=>row.kind===filters.value.kind))
 function matchesFilters(row,includeRisk=true){return Object.entries(filters.value).every(([key,value])=>{
 if(!value||key==='kind'||(key==='risk'&&!includeRisk))return true
 if(key==='start')return row.last>=`${value} 00:00:00`
 if(key==='end')return row.first<=`${value} 23:59:59`
 if(key==='ruleId')return row.matchedRuleIds?.includes(value)
 if(key==='search')return [row.id,row.alarmId,row.poolName,row.clusterName,...(row.members||[])].some(v=>String(v).toLowerCase().includes(value.toLowerCase()))
  if(['serviceId','serviceName','assetId'].includes(key))return true
  if(key==='clusterName'){const candidates=row.kind==='pool'?enriched.value.filter(r=>r.kind==='cluster'&&r.poolId===row.poolId):[row];return candidates.some(r=>String(r.clusterName).toLowerCase().includes(value.toLowerCase()))}
 return row[key]===value
})}
const filtered=computed(()=>viewRows.value.filter(row=>(!linkedIds.value||linkedIds.value.includes(row.id)||row.kind==='pool'&&row.members?.some(name=>enriched.value.some(c=>c.clusterName===name&&linkedIds.value.includes(c.id))))&&matchesFilters(row)))
const riskRows=computed(()=>viewRows.value.filter(row=>matchesFilters(row,false)))
const linkedIds=ref(null)
watch(()=>[filters.value.serviceId,filters.value.serviceName,filters.value.assetId],async()=>{try{const data=await refresh('balance',{filters:filters.value});if(data)linkedIds.value=data.pages.balance.linkedClusterIds||null}catch(e){loadError.value=e.message}},{deep:true})
const analysis=computed(()=>filtered.value.find(row=>row.id===analysisId.value)||filtered.value[0]),selectedRecord=computed(()=>enriched.value.find(row=>row.id===selectedId.value))
const clusterChartRows=computed(()=>{if(filters.value.kind==='cluster')return filtered.value;const pools=new Set(filtered.value.map(r=>r.poolId));return enriched.value.filter(r=>r.kind==='cluster'&&pools.has(r.poolId))})
const metricCards=computed(()=>{const s=analysis.value?.metrics||stats([]);return [{label:'当前三节点负载偏斜度',value:s.current,unit:'%',hint:'最后一个采样点'},{label:'最大负载偏斜度',value:s.max,unit:'%',hint:'所选24小时序列最大值'},{label:'尖峰值',value:s.peak,unit:'%',hint:'全天三节点CPU利用率最高值'},{label:'平均值',value:s.mean,unit:'%',hint:'负载偏斜度时间均值'},{label:'中位数',value:s.median,unit:'%',hint:'负载偏斜度时间中位数'}]})
const peakNodes=computed(()=>analysis.value?.series.reduce((best,s)=>!best||s.balance>best.balance?s:best,null)?.nodes||[0,0,0])
const pages=computed(()=>Math.max(1,Math.ceil(filtered.value.length/pageSize.value))),paged=computed(()=>filtered.value.slice((page.value-1)*pageSize.value,page.value*pageSize.value))
watch(paged,rows=>{const ids=new Set(rows.map(r=>r.id));selected.value=selected.value.filter(id=>ids.has(id))});watch([page,pageSize],()=>{selected.value=[]});watch(pages,n=>{if(page.value>n)page.value=n})
const format=v=>v==null?'—':Number(v).toFixed(2)
function query(value){if(value.start&&value.end&&value.start>value.end){queryError.value='发生开始日期不能晚于结束日期';return}queryError.value='';filters.value={...value};page.value=1;selected.value=[];syncRoute({...value,riskLevel:Object.keys(riskLevels).find(k=>riskLevels[k]===value.risk)||''})}
function reset(){query(empty())}function riskFilter(level){query({...filters.value,risk:filters.value.risk===level?'':level})}
function changeSize(size){pageSize.value=size;page.value=1;selected.value=[]}
function select(id,checked){selected.value=checked?[...new Set([...selected.value,id])]:selected.value.filter(v=>v!==id)}function selectAll(checked){selected.value=checked?paged.value.map(r=>r.id):[]}
function analyze(id){analysisId.value=id;document.querySelector('.latency_a_ms-analysis')?.scrollIntoView({behavior:'smooth',block:'start'})}
async function exportRows(rows){try{await exportPlatform('balance',rows,'负载偏斜告警记录.csv',{points:points.value});notice.value=`已导出授权范围内 ${rows.length} 条记录（${points.value}点采样）`}catch(e){notice.value=e.message}}
async function handleAction(action,payload,actor,done){try{if(loadError.value)throw new Error('本地演示数据加载异常，未覆盖原数据');const index=records.value.findIndex(r=>r.id===selectedId.value);if(index<0)throw new Error('告警记录不存在');const updated=transition(records.value[index],action,payload,actor),next=records.value.map(r=>r.id===updated.id?updated:r);records.value=await persist(next);notice.value=`${updated.alarmId} 已更新为${updated.status}（后端已保存）`;done({})}catch(error){done({error:error.name==='QuotaExceededError'?'浏览器存储空间不足，本次修改未保存':error.message})}}
const syncRoute=useRouteQuery([...Object.keys(empty()),'riskLevel'],q=>{filters.value={...empty(),...Object.fromEntries(Object.keys(empty()).filter(k=>q[k]).map(k=>[k,q[k]]))};filters.value.kind=['cluster','pool'].includes(q.kind)?q.kind:'cluster';filters.value.risk=riskLevels[q.riskLevel]||(['轻度','中度','严重'].includes(q.risk)?q.risk:'');page.value=1;selected.value=[];queryError.value='';analysisId.value=''})
</script>
<style src="../components/Balance/analysis/balance.css"></style>
