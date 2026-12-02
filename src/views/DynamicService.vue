<template>
<header><TopNav /></header>
<main class="ds-page">
 <div class="ds-page-head"><div><h2>动态服务与接入决策</h2><p>资源负载增量预测 · 三节点接入对比 · 模拟评估 <span class="ds-badge">后端计算 · 仿真数据</span></p></div><span class="ds-muted">所有观测、模型结果及容量均为模拟数据</span></div>
 <p v-if="notice" role="status" class="ds-message">{{ notice }}<button aria-label="关闭提示" @click="notice=''">×</button></p><p v-if="error" role="alert" class="ds-error">{{ error }}</p>

 <div class="ds-original-stats" v-if="forecastData"><Statspanel :summary="riskStats" :horizon="applied.horizon" /></div>
 <LegacyRiskPanel @summary="riskStats=$event" />
 <section class="ds-panel ds-business-entry"><div><h3>资源变更与调度试算</h3><p>{{ business.type }} · {{ business.serviceName }}（{{ business.serviceId }}）· {{ clusters.find(s=>s.id===business.clusterId)?.name }}</p><small>填写部署、扩容、迁移或下线参数；业务预测以所属集群为基准。</small></div><button class="ds-primary" :disabled="!forecastData||loading||conditionsDirty" @click="businessError='';showBusiness=true">{{ businessResult?'调整业务并重新预测':'设置业务并预测' }}</button></section>
 <nav class="ds-tabs" role="tablist" aria-label="动态服务内容"><button v-for="(label,i) in tabs" :key="label" :id="`ds-tab-${i}`" role="tab" :aria-selected="tab===label" :class="{active:tab===label}" :tabindex="tab===label?0:-1" :disabled="loading" aria-controls="ds-tab-panel" @click="tab=label" @keydown="tabKey($event,i)">{{ label }}</button></nav>
 <section id="ds-tab-panel" role="tabpanel" :aria-busy="loading" :aria-labelledby="`ds-tab-${tabs.indexOf(tab)}`">
  <template v-if="tab==='资源负载预测'">
   <section v-if="forecastData" class="ds-panel"><div class="ds-panel-head"><h3>{{ forecastData.object.name }} · 三节点资源负载预测</h3><span class="ds-muted">实线历史观测，虚线未来预测（vCPU）</span></div><div class="ds-load-forecast"><DecisionChart :option="loadOption" /></div></section>
   <template v-if="businessResult"><div class="ds-result-kpis"><div v-for="[label,value,unit] in resultCards" :key="label"><span>{{ label }}</span><strong>{{ value }} <small>{{ unit }}</small></strong></div></div><p class="ds-result-summary">{{ businessResult.input.type }}预测：CPU净变动 {{ businessResult.deltaRated>=0?'+':'' }}{{ businessResult.deltaRated }} vCPU；上线 {{ businessResult.input.commission }}。当前对比采用{{ recommendation?`推荐${recommendation.best.node}节点方案`:`待评估${comparisonResult.node}节点方案` }}。</p><LoadComparison :key="businessResult.id" :result="comparisonResult" /><NodeRecommendation :result="businessResult" :recommendation="recommendation" :orders="orders" :created="created" :error="decisionError" :busy="decisionBusy||conditionsDirty" @recommend="generateRecommendation" @create="createOrder" @view-order="viewOrder" /></template>
   <p v-else class="ds-panel ds-empty">尚未执行资源变更试算。点击“设置业务并预测”，完成业务输入后可查看三节点负载率、峰谷比和候选接入方案。</p>
  </template>
  <ForecastEvaluation v-else-if="tab==='模型评估'&&forecastData" :conditions="applied" :orders="orders" />
  <section v-else-if="tab==='响应时延 / CPU利用率预测'&&forecastData" class="ds-panel"><div class="ds-panel-head"><h3>{{ forecastData.object.name }} · 响应时延 / CPU利用率预测</h3><span class="ds-muted">保留六个预测区域，准确率按模拟 MAPE 换算</span></div><div class="ds-legacy-grid"><section v-for="(title,i) in legacyTitles" :key="title"><h4>{{ title }}</h4><div class="ds-legacy-chart"><LegacyForecastLine v-if="i%3!==2" :unit="i<3?'ms':'%'" :node-mode="i%3===0?'single':'three'" v-bind="chartBindings" :metric="i<3?forecastData.latency:forecastData.utilization" :labels="forecastData.labels" @update:area="changeArea" @update:cluster="changeCluster" /><LegacyAccuracyChart v-else :metric-key="i<3?'latency':'utilization'" v-bind="chartBindings" :metrics="forecastData.modelMetrics" @update:area="changeArea" @update:cluster="changeCluster" /></div></section></div><p class="ds-muted">准确率＝max(0,100−MAPE)，并非真实模型验证成绩；完整MAE、RMSE、MAPE在“模型评估”中查看。</p></section>
  <p v-else class="ds-empty">暂无有效预测结果，请检查条件并重新计算。</p>
 </section>
 <AiInsight v-if="tab==='资源负载预测'" scene="plan" title="方案决策解读" :context="{runId:businessResult?.id}" :disabled="!businessResult||conditionsDirty||decisionBusy||loading||restoringSaved" hint="完成上方业务预测后，千问可解读后端候选方案、容量约束和管理复核事项。" description="基于本次已保存的业务预测，解读方案取舍与复核前提；保留原有推荐和工单审批流程。" />
 <BusinessForecastForm v-if="showBusiness&&forecastData" :value="business" :target-clusters="targetClusters" :error="businessError" :busy="decisionBusy" :end="applied.end" @close="showBusiness=false" @predict="runBusiness" />
</main>
</template>
<script setup>
import {backend,api as platformApi} from '@/services/platform'
import {computed,ref,reactive,onMounted,nextTick,watch} from 'vue';import {useRouter,useRoute} from 'vue-router'
import TopNav from '@/components/TopNav.vue'
import AiInsight from '@/components/ai/AiInsight.vue'
import Statspanel from '@/components/DynamicService/Statspanel.vue'
import LegacyForecastLine from '@/components/DynamicService/LegacyForecastLine.vue'
import LegacyAccuracyChart from '@/components/DynamicService/LegacyAccuracyChart.vue'
import LegacyRiskPanel from '@/components/DynamicService/table.vue'
import DecisionChart from '@/components/DynamicService/decision/DecisionChart.vue'
import BusinessForecastForm from '@/components/DynamicService/decision/BusinessForecastForm.vue'
import LoadComparison from '@/components/DynamicService/decision/LoadComparison.vue'
import NodeRecommendation from '@/components/DynamicService/decision/NodeRecommendation.vue'
import ForecastEvaluation from '@/components/DynamicService/decision/ForecastEvaluation.vue'
import {clusters,models,objectOptions,forecast,defaultBusiness,predictBusiness,recommend,round,timeLabel} from '@/components/DynamicService/decision/model'
import {readOrders,fetchOrders,writeOrder} from '@/components/DynamicService/decision/workOrders'
import {forecastOption} from '@/components/DynamicService/decision/chartOptions'
const router=useRouter(),route=useRoute(),defaults=()=>({kind:'cluster',objectId:clusters[0]?.id,metric:'load',model:backend.pages.dynamic.predictionConfig?.adapter||'previous_day',start:timeLabel(new Date(backend.meta.asOf+'T23:00').getTime()-(Number(backend.pages.dynamic.predictionConfig?.params?.seqLen||24)-1)*3600000).replace(' ','T'),end:backend.meta.asOf+'T23:00',horizon:Number(backend.pages.dynamic.predictionConfig?.params?.predLen||4)})
const draft=reactive(defaults()),applied=ref(defaults()),forecastData=ref(null),orders=ref([]),loading=ref(false),error=ref(''),notice=ref(''),tab=ref('资源负载预测'),showBusiness=ref(false),business=ref(defaultBusiness()),businessResult=ref(null),recommendation=ref(null),created=ref(null),businessError=ref(''),decisionError=ref(''),decisionBusy=ref(false)
const tabs=['资源负载预测','模型评估','响应时延 / CPU利用率预测'],areas=[...new Set(clusters.map(s=>s.area))],legacyTitles=['集群单节点响应时延预测','集群多节点副本响应时延预测','集群响应时延预测模型准确率','集群单节点CPU利用率预测','集群多节点副本CPU利用率预测','集群CPU利用率预测模型准确率']
try{orders.value=readOrders()}catch(e){error.value=`读取后端工单失败：${e.message}`}
const availableObjects=computed(()=>objectOptions(draft.kind,orders.value)),conditionsDirty=computed(()=>JSON.stringify(draft)!==JSON.stringify(applied.value)),targetClusters=computed(()=>applied.value.kind==='pool'?clusters.filter(s=>s.poolId===applied.value.objectId):clusters.filter(s=>s.id===forecastData.value?.object.clusterId))

const comparisonResult=computed(()=>recommendation.value?.best.result||businessResult.value),loadOption=computed(()=>forecastData.value?forecastOption(forecastData.value.load,forecastData.value.labels,'vCPU'):{}),resultCards=computed(()=>{const r=comparisonResult.value;if(!r)return [];return [['区间起点基准资源负载',round(r.before[0].reduce((sum,v)=>sum+v,0)),'vCPU'],[r.input.type==='下线'?'额定减少资源负载':r.input.type==='迁移'?'额定迁移资源负载':'额定净增资源负载',Math.abs(r.deltaRated),'vCPU'],['区间起点预测后资源负载',round(r.after[0].reduce((sum,v)=>sum+v,0)),'vCPU'],['预测后峰值',r.comparison.afterSummary.peak,'vCPU'],['峰值时段',r.comparison.peakTime,'']]})
const riskStats=ref({low:0,medium:0,high:0})
const chartBindings=computed(()=>{const cluster=clusters.find(s=>s.id===forecastData.value?.object.clusterId)||clusters[0];return {area:cluster.area,cluster:cluster.name,areas,clusters:clusters.filter(s=>s.area===cluster.area)}})
async function runForecast(){if(loading.value)return;loading.value=true;error.value='';await nextTick();try{const object=availableObjects.value.find(o=>o.id===draft.objectId);if(!object)throw new Error('请选择有效的预测对象');const result=await forecast({...draft},object);forecastData.value=result;applied.value={...draft};const form=defaultBusiness(object.clusterId);form.period=Number(draft.horizon);form.commission=timeLabel(result.futureTimes[0]).replace(' ','T');if(object.kind==='service'||object.kind==='order'){form.serviceId=object.serviceId;form.serviceName=object.serviceName}if(object.kind==='order'){form.type=['部署','扩容','迁移','下线'].includes(object.businessType)?object.businessType:'部署';form.placement=object.placement||'单节点';form.originalNode=['A','B','C'].includes(object.originalNode)?object.originalNode:'';form.requestedLoad=object.estimatedLoad||5;form.orderId=object.id}business.value=form;businessResult.value=null;recommendation.value=null;created.value=null;decisionError.value='';tab.value=draft.metric==='load'?'资源负载预测':'响应时延 / CPU利用率预测'}catch(e){error.value=e.message}finally{loading.value=false}}
function changeArea(area){const s=clusters.find(s=>s.area===area);if(s){Object.assign(draft,{kind:'cluster',objectId:s.id,metric:tab.value==='响应时延 / CPU利用率预测'?(draft.metric==='utilization'?'utilization':'latency'):draft.metric});runForecast()}}
function changeCluster(name){const s=clusters.find(s=>s.name===name);if(s){Object.assign(draft,{kind:'cluster',objectId:s.id,metric:tab.value==='响应时延 / CPU利用率预测'?(draft.metric==='utilization'?'utilization':'latency'):draft.metric});runForecast()}}
async function runBusiness(form){if(conditionsDirty.value){businessError.value='预测条件已改变，请先更新预测结果';return}decisionBusy.value=true;businessError.value='';await nextTick();try{const result=await predictBusiness(form,{...applied.value,objectClusterId:forecastData.value.object.clusterId});business.value=JSON.parse(JSON.stringify(form));businessResult.value=result;router.replace({query:{...route.query,runId:result.id}});recommendation.value=null;created.value=null;decisionError.value='';tab.value='资源负载预测';showBusiness.value=false;notice.value=`${form.type}资源负载预测已完成，结果由当前输入与所属集群模拟曲线计算`}catch(e){businessError.value=e.message}finally{decisionBusy.value=false}}
async function generateRecommendation(){if(decisionBusy.value)return;decisionBusy.value=true;decisionError.value='';try{if(conditionsDirty.value)throw new Error('请先更新预测结果');recommendation.value=await recommend(businessResult.value);orders.value=await fetchOrders({serviceId:businessResult.value.input.serviceId,cluster:businessResult.value.target.name,businessType:businessResult.value.input.type})}catch(e){decisionError.value=e.message}finally{decisionBusy.value=false}}
async function createOrder(associateId){if(decisionBusy.value)return;decisionBusy.value=true;decisionError.value='';try{if(conditionsDirty.value)throw new Error('预测条件已改变，请重新计算');created.value=await writeOrder(businessResult.value,recommendation.value,associateId);orders.value=await fetchOrders({serviceId:businessResult.value.input.serviceId,cluster:businessResult.value.target.name,businessType:businessResult.value.input.type});notice.value=`工单 ${created.value.id} 已保存到后端，等待工单分配`}catch(e){decisionError.value=e.name==='QuotaExceededError'?'浏览器存储空间不足，工单未保存':e.message}finally{decisionBusy.value=false}}
function viewOrder(){if(created.value)router.push({path:'/workorder',query:{orderId:created.value.id}})}
function tabKey(event,i){if(loading.value)return;if(['ArrowLeft','ArrowRight','Home','End'].includes(event.key)){event.preventDefault();const n=event.key==='Home'?0:event.key==='End'?tabs.length-1:(i+(event.key==='ArrowRight'?1:tabs.length-1))%tabs.length;tab.value=tabs[n];nextTick(()=>document.getElementById(`ds-tab-${n}`)?.focus())}}
let restoreSequence=0
const restoringSaved=ref(false)
async function restoreSavedRun(runId){
 const current=++restoreSequence
 restoringSaved.value=true;loading.value=true;businessResult.value=null;recommendation.value=null
 try{
  const saved=await platformApi('/business/runs/'+encodeURIComponent(runId))
  if(current!==restoreSequence)return
  for(const key of Object.keys(defaults()))if(saved.conditions[key]!==undefined)draft[key]=saved.conditions[key]
  loading.value=false
  await runForecast()
  if(current!==restoreSequence||error.value)return
  businessResult.value=saved;business.value=JSON.parse(JSON.stringify(saved.input));tab.value='资源负载预测'
  if(saved.input.placement==='单节点'&&['部署','扩容'].includes(saved.input.type)){
   const restored=await recommend(saved)
   if(current===restoreSequence)recommendation.value=restored
  }
 }catch(e){if(current===restoreSequence)error.value='已保存方案无法恢复：'+e.message+'；请重新执行业务预测。'}
 finally{if(current===restoreSequence){restoringSaved.value=false;loading.value=false}}
}
watch(()=>route.query.runId,runId=>{
 if(runId===businessResult.value?.id)return
 if(typeof runId==='string'&&runId)restoreSavedRun(runId)
 else{restoreSequence++;restoringSaved.value=false;loading.value=false;runForecast()}
})
onMounted(async()=>{try{orders.value=await fetchOrders()}catch(e){error.value=e.message}const runId=route.query.runId;if(typeof runId==='string'&&runId)restoreSavedRun(runId);else runForecast()})
</script>
<style src="../components/DynamicService/decision/dynamic-decision.css"></style>
