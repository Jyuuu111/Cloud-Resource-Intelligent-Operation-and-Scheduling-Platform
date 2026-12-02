<template>
<header><TopNav /></header>
<main class="pp-page">
 <p v-if="loadError" role="alert" class="pp-error">{{ loadError }} <button @click="reload">重新加载</button></p><p v-if="notice" class="pp-success" role="status">{{ notice }}</p>
 <div class="main-container profile-original">
  <div class="row row-1"><div class="col col-1"><div class="sub-row sub-row-1 profile-tech-card profile-stat-card"><user_number :count="total" /></div><div class="sub-row sub-row-2 profile-tech-card profile-stat-card" title="按后端服务档案创建月份统计，不使用分类生成日期"><newuser :available="true" :count="birthStats.current" /></div></div><div class="col col-2 profile-gauges"><ResourceGauges :profile-data="charts.gauges" /></div><div class="col col-3"><div class="sub-row sub-row-1 profile-tech-card profile-stat-card"><MonthOnMonthRate :available="birthStats.previous>0" :month-on-month="birthStats.previous?(birthStats.current-birthStats.previous)/birthStats.previous:0" /></div><div class="sub-row sub-row-2 profile-tech-card profile-stat-card"><yearonyear :available="birthStats.lastYear>0" :year-on-year="birthStats.lastYear?(birthStats.current-birthStats.lastYear)/birthStats.lastYear:0" /></div></div></div>
  <div class="row row-2"><div class="col profile-tech-card profile-chart-card"><ServiceTypeDistribution :profile-data="charts.distribution" @select="chooseServiceType" /></div><div class="col profile-tech-card profile-chart-card"><ResourceStability :profile-data="charts.stability" /></div><div class="col profile-tech-card profile-chart-card"><SeasonalAnalysis :profile-data="charts.seasonal" /></div></div>
  <div class="row row-3"><div class="col profile-tech-card profile-chart-card"><LoadAnalysis :profile-data="charts.trend" /></div><div class="col profile-tech-card profile-chart-card"><CapacitySmartExpansion /></div><div class="col profile-tech-card profile-chart-card"><PeakHourAnalysis :profile-data="charts.peak" @point="onPeak" /></div></div>
 </div>
 <section ref="list" class="pp-panel pp-user-list"><header><div><h2>服务画像明细 <small>当前筛选 {{ total }} 条</small></h2><p>图表汇总覆盖当前筛选的全部服务，稳定性显示最近31天；容量分析读取同源后端采样，缺少申报容量时显示资料不足。高CPU需求口径为平均资源负载 ≥ 10 vCPU，新增按服务档案创建月份统计，比较期为0时同比环比显示“暂无”。</p></div><div><button @click="checklist=true">集群整体资源负载清单</button><button v-permission="'profile:export'" :disabled="!total" @click="download">导出当前筛选</button></div></header>
 <PortraitFilters :value="filters" :clusters="clusters" :categories="categories" @query="query" @reset="reset" />
 <div class="pp-management-groups" aria-label="管理群体筛选"><button v-for="group in groupCounts" :key="group.key" type="button" :class="['pp-management-group',group.tone,{active:filters.group===group.key}]" :aria-pressed="filters.group===group.key" :title="group.hint" @click="toggleGroup(group.key)"><span>{{ group.name }}</span><strong>{{ group.count }} <small>个服务</small></strong><span class="pp-group-hint">{{ group.hint }}</span></button><button v-if="filters.group" type="button" class="pp-clear-group" @click="toggleGroup(filters.group)">查看全部群体</button></div>
 <div class="pp-group-insight"><AiInsight scene="profile" title="群体管理建议" :context="filters" :disabled="!total||!!loadError" hint="当前筛选没有可分析的画像，请调整筛选。" description="结合当前筛选的保障关注群体、可调候选及画像复核需求生成建议；按需请求千问，结果保存到后台。" /></div>
 <div class="pp-scope-stats">当前结果：<span v-for="s in loadSummary" :key="s.name">{{ s.name }} {{ s.count }} 个服务（{{ s.percent }}%）</span><span>人工已校验 {{ checkedCount }} 个服务</span></div><p class="pp-muted">分类可信程度：基于演示特征的明确规则判定，暂无经过训练与校准的概率置信度。</p>
 <PortraitTable :rows="paged" @open="open" /><footer class="pp-paging"><span>共 {{ total }} 条 · 第 {{ page }}/{{ pages }} 页</span><label>每页<select v-model.number="pageSize" aria-label="画像每页条数"><option :value="10">10</option><option :value="20">20</option><option :value="50">50</option></select></label><button :disabled="page===1" @click="page--">上一页</button><button :disabled="page>=pages" @click="page++">下一页</button></footer></section>
 <PortraitReport v-if="selected" :key="selected.id+mode" :row="selected" :mode="mode" :error="saveError" :busy="busy" :success="saveSuccess" @close="selectedId=''" @mode="mode=$event;saveError='';saveSuccess=''" @save="save" />
 <FeatureChecklist v-if="checklist" :filters="filters" @close="checklist=false" />
</main></template>
<script setup>
import {exportPlatform,backend,refresh} from '@/services/platform'
import AiInsight from '@/components/ai/AiInsight.vue'
import {managementGroups} from '@/components/ServiceProfile/portrait/groups'
import {ref,computed,watch,nextTick,onBeforeUnmount} from 'vue'
import TopNav from '@/components/TopNav.vue'
import user_number from '@/components/ServiceProfile/user_number.vue'
import newuser from '@/components/ServiceProfile/newuser.vue'
import yearonyear from '@/components/ServiceProfile/yearonyear.vue'
import MonthOnMonthRate from '@/components/ServiceProfile/monthonmonth.vue'
import ResourceGauges from '@/components/ServiceProfile/ResourceGauges.vue'
import ResourceStability from '@/components/ServiceProfile/ResourceStability.vue'
import SeasonalAnalysis from '@/components/ServiceProfile/SeasonalAnalysis.vue'
import LoadAnalysis from '@/components/ServiceProfile/LoadAnalysis.vue'
import PeakHourAnalysis from '@/components/ServiceProfile/PeakHourAnalysis.vue'
import ServiceTypeDistribution from '@/components/ServiceProfile/ServiceTypeDistribution.vue'
import CapacitySmartExpansion from '@/components/ServiceProfile/CapacitySmartExpansion.vue'
import PortraitFilters from '@/components/ServiceProfile/portrait/PortraitFilters.vue'
import PortraitTable from '@/components/ServiceProfile/portrait/PortraitTable.vue'
import PortraitReport from '@/components/ServiceProfile/portrait/PortraitReport.vue'
import FeatureChecklist from '@/components/ServiceProfile/portrait/FeatureChecklist.vue'
import {loadUsers,chartData,emptyFilters,review,persist} from '@/components/ServiceProfile/portrait/model'
import {usageCategories} from '@/components/Dashboard/usageCategories'
import {useRouteQuery} from '@/composables/useOverviewNavigation'
const rows=ref([]),filters=ref(emptyFilters()),loadError=ref(''),notice=ref(''),page=ref(1),pageSize=ref(10),selectedId=ref(''),mode=ref('report'),busy=ref(false),saveError=ref(''),saveSuccess=ref(''),checklist=ref(false),list=ref(null)
async function reload(){try{const data=await refresh('profile',{page:page.value,limit:pageSize.value,filters:filters.value});if(data){rows.value=loadUsers();page.value=data.pages.profile.paging.page;loadError.value=''}}catch(e){loadError.value=e.message}}
const total=computed(()=>backend.pages.profile?.total||0),birthStats=computed(()=>backend.pages.profile?.birthStats||{current:0,previous:0,lastYear:0})
const filtered=computed(()=>rows.value),charts=computed(()=>backend.pages.profile?.charts||chartData([])),clusters=computed(()=>(backend.pages.profile?.clusters||[]).map(s=>s.name)),categories=computed(()=>usageCategories),selected=computed(()=>rows.value.find(r=>r.id===selectedId.value)),pages=computed(()=>Math.max(1,Math.ceil(total.value/pageSize.value))),paged=computed(()=>rows.value)
const loadSummary=computed(()=>backend.pages.profile?.loadSummary||[]),checkedCount=computed(()=>backend.pages.profile?.checked||0)
const groupCounts=computed(()=>managementGroups.map(group=>({...group,count:backend.pages.profile?.groupCounts?.[group.key]||0})))
function toggleGroup(group){query({...filters.value,group:filters.value.group===group?'':group})}
watch(pageSize,()=>page.value=1);watch(pages,n=>{if(page.value>n)page.value=n})
const syncRoute=useRouteQuery([...Object.keys(emptyFilters()),'view'],q=>{filters.value={...emptyFilters(),...Object.fromEntries(Object.keys(emptyFilters()).map(k=>[k,q[k]||'']))};if(filters.value.group&&!managementGroups.some(g=>g.key===filters.value.group))filters.value.group='';page.value=1})
function query(value){filters.value={...value};page.value=1;syncRoute(value)}
function reset(){query(emptyFilters())}
function chooseType(type){query({...filters.value,loadType:type});scrollList()}
function chooseServiceType(type){query({...filters.value,serviceType:type});scrollList()}
function scrollList(){nextTick(()=>list.value?.scrollIntoView({behavior:'smooth',block:'start'}))}
function open(next,id){selectedId.value=id;mode.value=next;saveError.value='';saveSuccess.value=''}
async function save(form){busy.value=true;saveError.value='';try{if(loadError.value)throw new Error('数据读取异常，未覆盖原本地记录');const editedId=selected.value.id,updated=review(selected.value,form.type,form.notes,form.actor),next=rows.value.map(r=>r.id===updated.id?updated:r);rows.value=await persist(next);saveSuccess.value=`校验保存成功：${updated.currentType} / ${updated.checkStatus}，已保存到后端数据库`;notice.value=saveSuccess.value;mode.value='report';if(!rows.value.some(r=>r.id===editedId))selectedId.value=''}catch(e){saveError.value=e.name==='QuotaExceededError'?'浏览器存储空间不足，校验未保存':e.message}finally{busy.value=false}}
async function download(){try{await exportPlatform('profile',filtered.value,'服务画像.csv',{filters:filters.value});notice.value=`已生成当前筛选的 ${total.value} 条服务 CSV 清单`}catch(e){notice.value=e.message}}
function onPeak(point){notice.value=`当前筛选服务 ${point.hour} 汇总资源负载：${point.load} ${point.unit}`}
let timer
watch([page,pageSize,filters],()=>{clearTimeout(timer);timer=setTimeout(reload,80)},{deep:true})
watch(()=>backend.pages.profile,data=>{if(data)rows.value=loadUsers()})
onBeforeUnmount(()=>clearTimeout(timer))
reload()
</script>
<style scoped src="../components/ServiceProfile/portrait/profile-panels.css"></style>

<style src="../components/ServiceProfile/portrait/portrait.css"></style>
