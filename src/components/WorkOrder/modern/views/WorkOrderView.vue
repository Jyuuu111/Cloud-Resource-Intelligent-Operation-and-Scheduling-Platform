<template>
  <main class="tech-page workorder-surface">
    <p v-if="error" role="alert">{{ error }} <TechButton @click="load().catch(() => {})">重试</TechButton></p>
    <p v-if="intakeNotice" class="intake-notice" role="status">{{ intakeNotice }}</p>
    <StatStrip :items="cards" :columns="6" />
    <div class="overview-row">
      <TechPanel title="工单状态分布"><WorkOrderStatusChart v-if="snapshot" :items="snapshot.statusDist" /></TechPanel>
      <TechPanel title="近7天工单趋势" hint="演示数据"><LineTrend v-if="snapshot" :labels="snapshot.trend.labels" :series="snapshot.trend.series" unit="单" /></TechPanel>
      <TechPanel title="工单类型分布"><BarRank :items="typeDistribution" unit=" 单" /></TechPanel>
    </div>
    <TechPanel title="工单筛选" class="filter-panel">
      <p v-if="filters.overdue==='1'">当前显示已超时或超过后端处理期限的未完成工单，可点击重置查看全部。</p><form class="order-filters" @submit.prevent="applyFilters">
        <label>工单编号<input v-model="draft.id" placeholder="请输入工单编号"></label>
        <label>服务编号<input v-model="draft.serviceId" placeholder="请输入服务编号"></label>
        <label>所属集群<select v-model="draft.cluster"><option value="">全部集群</option><option v-for="cluster in clusters" :key="cluster">{{ cluster }}</option></select></label>
        <label>工单类型<select v-model="draft.businessType"><option value="">全部类型</option><option v-if="draft.businessType&&!types.includes(draft.businessType)">{{ draft.businessType }}</option><option v-for="type in types" :key="type">{{ type }}</option></select></label>
        <label>推荐节点归属<select v-model="draft.recommendedNode"><option value="">全部</option><option v-for="p in ['A','B','C','ABC']" :key="p" :value="p">{{ p }} 相</option><option value="none">待推荐</option></select></label>
        <label>实际接入节点归属<select v-model="draft.actualNode"><option value="">全部</option><option v-for="p in ['A','B','C','ABC']" :key="p" :value="p">{{ p }} 相</option><option value="none">待反馈</option></select></label>
        <label>工单状态<select v-model="draft.status"><option value="">全部状态</option><option v-for="s in statuses" :key="s">{{ s }}</option></select></label>
        <label>负责人<select v-model="draft.worker"><option value="">全部</option><option v-for="w in snapshot?.workers || []" :key="w.id">{{ w.name }}</option></select></label>
        <label>工单等级<select v-model="draft.level"><option value="">全部等级</option><option>高</option><option>中</option><option>低</option></select></label>
        <label>创建时间<input v-model="draft.start" type="date" aria-label="创建开始日期"></label>
        <label>至<input v-model="draft.end" type="date" aria-label="创建结束日期"></label>
        <div class="filter-buttons"><button class="query-button" type="submit">查询</button><TechButton @click="resetFilters">重置</TechButton></div>
      </form><p v-if="filterError" role="alert">{{ filterError }}</p>
    </TechPanel>
    <TechPanel title="工单列表" :hint="`共 ${total} 条`" class="orders-panel">
      <template #actions><TechButton size="sm" v-permission="'workorder:create'" variant="primary" @click="intakeMode='manual'">录入工单</TechButton><TechButton size="sm" v-permission="'workorder:create'" @click="intakeMode='import'">上传工单</TechButton><TechButton size="sm" @click="showWorkers = !showWorkers">{{ showWorkers ? '收起工人管理' : '工人管理' }}</TechButton><TechButton size="sm" v-permission="'workorder:export'" :disabled="!total" @click="exportOrders">导出{{ checked.length ? '选中' : '列表' }}</TechButton></template>
      <TechTable v-if="showWorkers" :columns="workerColumns" :rows="snapshot?.workers || []" class="workers-table" row-key="id" />
      <TechTable :columns="orderColumns" :rows="paged" :loading="loading" row-key="id" class="orders-table" dense>
        <template #cell-check="{ row }"><input v-model="checked" type="checkbox" :value="row.id" :aria-label="`选择工单 ${row.id}`"></template>
        <template #cell-id="{ value }"><span class="order-code">{{ value }}</span></template>
        <template #cell-status="{ value }"><TechTag :text="value === '待派单' ? '待分配' : value" :tone="['已闭环','已完成'].includes(value) ? 'ok' : ['已超时','已退回'].includes(value) ? 'danger' : value === '待审核' ? 'purple' : value === '处理中' ? 'blue' : 'warn'" :dot="false" /></template>
        <template #cell-actions="{ row }"><div class="row-actions"><TechButton v-if="row.status === '待派单'" v-permission="'workorder:assign'" size="sm" @click="selectedId = row.id">分配</TechButton><TechButton size="sm" @click="selectedId = row.id">查看</TechButton><TechButton v-if="['处理中','已超时','待反馈','已退回'].includes(row.status)" size="sm" @click="selectedId = row.id">反馈</TechButton></div></template>
      </TechTable>
      <div class="order-pagination"><span>共 {{ total }} 条</span><label>每页 <select v-model.number="pageSize" @change="page = 1"><option :value="10">10 条</option><option :value="20">20 条</option><option :value="50">50 条</option></select></label><TechButton size="sm" :disabled="page <= 1" @click="page--">‹</TechButton><TechButton v-for="n in visiblePages" :key="n" size="sm" :variant="page === n ? 'primary' : 'ghost'" @click="page=n">{{ n }}</TechButton><TechButton size="sm" :disabled="page >= pages" @click="page++">›</TechButton><span>第 {{ page }} / {{ pages }} 页</span></div>
    </TechPanel>
    <WorkOrderIntake v-if="intakeMode" :mode="intakeMode" @close="intakeMode=''" @created="intakeCreated" />
    <WorkOrderDetailModal v-if="selected" :key="selected.id" :order="selected" :workers="snapshot?.workers || []" @close="selectedId = null" @updated="updateOrder" />
  </main>
</template>
<script setup>
import { computed, ref, reactive, watch,onBeforeUnmount } from 'vue'
import {useRoute} from 'vue-router'
import {useRouteQuery} from '@/composables/useOverviewNavigation'
import TechPanel from '../components/ui/TechPanel.vue'
import StatStrip from '../components/ui/StatStrip.vue'
import TechTable from '../components/ui/TechTable.vue'
import TechTag from '../components/ui/TechTag.vue'
import TechButton from '../components/ui/TechButton.vue'
import LineTrend from '../components/charts/LineTrend.vue'
import WorkOrderStatusChart from '../components/charts/WorkOrderStatusChart.vue'
import BarRank from '../components/charts/BarRank.vue'
import WorkOrderIntake from '../components/WorkOrderIntake.vue'
import WorkOrderDetailModal from '../components/WorkOrderDetailModal.vue'
import {exportPlatform,page as backendPage,refresh,api,backend} from '@/services/platform'

const snapshot=ref(backendPage('workorder')),loading=computed(()=>backend.loading),error=ref('')
async function load(){try{await refresh('workorder',{page:page.value,limit:pageSize.value,filters:filters.value});snapshot.value=backendPage('workorder');error.value=''}catch(e){error.value=e.message}}
const route=useRoute()
const selectedId = ref(null), showWorkers = ref(false), checked = ref([]), page = ref(1), pageSize = ref(10), filterError = ref('')
const emptyFilters = () => ({id:'',policyId:'',overdue:'',serviceId:'',cluster:'',businessType:'',recommendedNode:'',actualNode:'',status:'',worker:'',level:'',start:'',end:''})
const draft = reactive(emptyFilters()), filters = ref(emptyFilters())
const intakeMode=ref(''),intakeNotice=ref('')
function intakeCreated(result){intakeMode.value='';updateOrder();intakeNotice.value=`已入库 ${result.count} 条工单，进入待分配队列；刷新后仍可查询。`;selectedId.value=result.ids[0]}
const types = ['部署','扩容','迁移','下线','负载治理','故障检修']
const statuses = ['待派单','已分配','处理中','待反馈','待审核','已退回','已超时','已完成','已闭环']
const clusters=computed(()=>(snapshot.value?.clusters||[]).map(s=>s.name))
watch(()=>[snapshot.value,route.query.orderId],([data,id])=>{if(data&&typeof id==='string'&&data.orders.some(o=>o.id===id))selectedId.value=id},{immediate:true})
const detail=ref(null)
const selected=computed(()=>detail.value||snapshot.value?.orders.find(o=>o.id===selectedId.value))
watch(selectedId,async id=>{detail.value=null;if(id){try{const data=await api('/v2/orders/'+encodeURIComponent(id));if(selectedId.value===id)detail.value=data.item}catch(e){filterError.value=e.message}}})
const filtered=computed(()=>snapshot.value?.orders||[]),total=computed(()=>snapshot.value?.paging?.total||0)
const pages=computed(()=>Math.max(1,Math.ceil(total.value/pageSize.value))),paged=computed(()=>filtered.value)
const visiblePages=computed(()=>Array.from({length:Math.min(7,pages.value)},(_,i)=>Math.min(Math.max(1,page.value-3),Math.max(1,pages.value-6))+i))
watch(pages, value => {if(page.value>value) page.value=value})
function applyFilters(){filterError.value='';if(draft.start && draft.end && draft.start>draft.end){filterError.value='开始日期不能晚于结束日期';return}filters.value={...draft};page.value=1;checked.value=[];syncRoute({...draft})}
function resetFilters(){Object.assign(draft,emptyFilters());applyFilters()}
function updateOrder(updated){snapshot.value=backendPage('workorder');if(updated?.id===selectedId.value)detail.value=updated}
const cards=computed(()=>{
 const dist=snapshot.value?.statusDist||[];const count=states=>dist.filter(o=>states.includes(o.name)).reduce((sum,o)=>sum+o.value,0)
 return [{label:'工单总数',value:snapshot.value?.totalOrders||0,tone:'cyan',icon:'tasks',hint:'当前工单统计'},{label:'待分配',value:count(['待派单']),tone:'ok',icon:'clock',hint:'等待分配负责人'},{label:'待运维反馈',value:count(['待反馈','已退回']),tone:'warn',icon:'service',hint:'等待补充运维资料'},{label:'处理中',value:count(['已分配','处理中','待审核']),tone:'blue',icon:'settings',hint:'运维处理及审核'},{label:'异常工单',value:count(['已超时']),tone:'danger',icon:'alert',hint:'需优先处理'},{label:'已完成',value:count(['已完成','已闭环']),tone:'ok',icon:'check',hint:'已完成及历史闭环'}]
})
const typeDistribution=computed(()=>snapshot.value?.typeDistribution||[])
const workerColumns=[{key:'name',label:'姓名'},{key:'active',label:'在办'},{key:'closed',label:'累计闭环'},{key:'rate',label:'按时率（%）'},{key:'score',label:'评分'}]
const node=(v,empty)=>v?`${v}节点`:empty
const orderColumns=[{key:'check',label:'选择',width:'44px'},{key:'id',label:'工单编号',width:'180px'},{key:'businessType',label:'业务类型',width:'80px'},{key:'serviceId',label:'服务编号',width:'125px'},{key:'cluster',label:'所属集群',width:'170px'},{key:'recommendedNode',label:'推荐节点归属',width:'90px',formatter:(_,o)=>node(o.recommendation?.node,'待推荐')},{key:'actualNode',label:'实际接入节点归属',width:'115px',formatter:v=>node(v,'待反馈')},{key:'estimatedLoad',label:'资源负载预估(vCPU)',width:'115px'},{key:'worker',label:'负责人',width:'90px',formatter:v=>v||'待分配'},{key:'createdAt',label:'创建时间',width:'175px'},{key:'status',label:'当前状态',width:'105px'},{key:'actions',label:'操作',width:'170px'}]
async function exportOrders(){try{await exportPlatform('workorder',checked.value.length?filtered.value.filter(o=>checked.value.includes(o.id)):filtered.value,'工单列表.csv',checked.value.length?{}:{filters:filters.value})}catch(e){filterError.value=e.message}}
const syncRoute=useRouteQuery(Object.keys(emptyFilters()),q=>{const values={...emptyFilters(),...q};if(values.status&&!statuses.includes(values.status))values.status='';Object.assign(draft,values);filters.value={...values};page.value=1;checked.value=[];filterError.value=''})
let timer
watch([page,pageSize,filters],()=>{clearTimeout(timer);timer=setTimeout(async()=>{try{const data=await refresh('workorder',{page:page.value,limit:pageSize.value,filters:filters.value});if(data){snapshot.value=backendPage('workorder');page.value=snapshot.value.paging.page;checked.value=[]}}catch(e){filterError.value=e.message}},80)},{deep:true,immediate:true})
onBeforeUnmount(()=>clearTimeout(timer))
</script>
<style scoped>
.intake-notice{margin:0;border:1px solid #3a856e;background:#1d806325;padding:10px 14px;color:#8ee4c8;border-radius:6px;font-size:14px}
.workorder-surface{display:flex;flex-direction:column;gap:14px;padding:16px 22px;color:var(--t-1);font-family:var(--font-ui);box-sizing:border-box;height:calc(100vh - 100px);min-height:720px;overflow:auto;background:linear-gradient(145deg,var(--bg-deep),var(--bg-base))}.workorder-surface :deep(*){box-sizing:border-box}.overview-row{display:grid;grid-template-columns:1.15fr 1.1fr .75fr;gap:14px;min-height:230px;flex:0 0 230px}.filter-panel{flex-shrink:0}.order-filters{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:12px;padding:6px 0}.order-filters label{display:flex;align-items:center;gap:8px;min-width:0;white-space:nowrap;font-size:12px;color:var(--t-2)}.order-filters input,.order-filters select,.order-pagination select{min-width:0;width:100%;height:30px;border:1px solid var(--line-cyan);border-radius:5px;background:var(--bg-panel);color:var(--t-1);padding:0 7px;color-scheme:dark}.filter-buttons{display:flex;gap:8px}.query-button{height:30px;border:1px solid var(--c-blue);border-radius:5px;background:var(--c-blue-deep);padding:0 22px;color:var(--t-1);cursor:pointer}.orders-panel{min-height:330px;flex:1}.orders-table :deep(table){min-width:1464px;table-layout:fixed}.orders-table :deep(td){overflow:hidden;text-overflow:ellipsis;height:34px}.order-code{color:var(--c-info);font-family:var(--font-num)}.row-actions{display:flex;gap:4px}.order-pagination{display:flex;gap:9px;align-items:center;justify-content:center;padding:12px 0 2px;font-size:12px;color:var(--t-2);flex-wrap:wrap}.order-pagination label{display:flex;gap:4px;align-items:center}.order-pagination select{width:65px;height:25px}.workers-table{min-height:160px;max-height:180px;flex:none;margin-bottom:12px}.workorder-surface :deep(.stat-card){padding:14px 18px;min-height:94px;background:linear-gradient(120deg,rgba(9,61,95,.6),var(--bg-panel-soft));border-color:var(--line-cyan)}.workorder-surface :deep(.stat-card__value .num){font-size:28px}.workorder-surface :deep(.stat-card__label){font-size:13px}.workorder-surface :deep(.stat-card__icon){width:25px;height:25px}.workorder-surface :deep(.tech-panel){background:linear-gradient(135deg,rgba(10,45,70,.85),var(--bg-panel-soft))}.workorder-surface :deep(.tech-panel__head){min-height:36px}.workorder-surface :deep(.tech-panel__title h3){font-size:14px}.workorder-surface :deep(.tech-tag.tone-purple){color:var(--c-blue-soft)}
@media(max-width:1150px){.order-filters{grid-template-columns:repeat(3,minmax(0,1fr))}.overview-row{flex-basis:210px;min-height:210px}.workorder-surface{padding:12px}}
@media(max-width:750px){.workorder-surface :deep(.stat-strip){grid-template-columns:repeat(3,minmax(0,1fr))!important}.overview-row{grid-template-columns:1fr;flex-basis:auto;min-height:660px}.order-filters{grid-template-columns:repeat(2,minmax(0,1fr))}}

/* Larger type and controls are scoped to the work-order feature. */
.workorder-surface{--fs-xs:13px;--fs-sm:14px;--fs-md:16px;--fs-lg:18px;font-size:15px}
.overview-row{grid-template-columns:1.05fr 1.1fr .85fr;min-height:240px;flex-basis:240px}
.workorder-surface :deep(.stat-card__label){font-size:16px}
.workorder-surface :deep(.stat-card__value .num){font-size:32px}
.workorder-surface :deep(.stat-card__hint){font-size:13px}
.workorder-surface :deep(.tech-panel__title h3){font-size:16px}
.workorder-surface :deep(.tech-panel__hint){font-size:13px}
.workorder-surface :deep(.tech-panel__head){min-height:42px}
.order-filters label,.order-filters input,.order-filters select,.query-button,.order-pagination,.order-pagination select{font-size:14px}
.order-filters input,.order-filters select,.query-button{height:34px}
.workorder-surface :deep(.tech-btn){height:30px;font-size:14px}
.workorder-surface :deep(.size-sm){height:28px;font-size:13px}
.workorder-surface :deep(table){font-size:14px}
.workorder-surface :deep(thead th){font-size:14px;padding:10px 8px;letter-spacing:0}
.orders-table :deep(td){height:40px;padding:7px 8px}
.orders-table :deep(table){min-width:1650px}
.orders-panel{min-height:370px}
@media(max-width:1150px){.overview-row{flex-basis:240px;min-height:240px}}
@media(max-width:750px){.overview-row{grid-template-columns:1fr;flex-basis:auto;min-height:750px}}

</style>
