<template>
 <header><TopNav /></header>
 <main class="base-node-page">
  <div class="base-page-head"><div><h2>集群服务节点归属数据管理</h2><p>服务部署与节点归属维护、校核及修改追溯 <span class="base-demo-label">后端仿真数据</span></p></div><div class="base-head-actions"><button v-permission="'data:import'" @click="openImport">批量导入</button><button v-permission="'data:export'" @click="exportScope='filtered';dialog='export'">导出数据</button><button v-permission="'data:create'" class="base-primary" @click="openRecord('add')">＋ 新增记录</button></div></div>
  <p v-if="loadError" class="base-errors" role="alert">{{ loadError }} <button @click="reload">重新加载</button></p>
  <p v-if="notice" class="base-message" role="status">{{ notice }}<button aria-label="关闭提示" @click="notice=''">×</button></p>
  <StatCard :rows="records" :summary="backend.pages.baselib?.stats" :active="cardFilter" @filter="cardClicked" />
  <div v-if="entryView" class="base-filter-hint">首页入口：{{ entryView==='clusters'?'集群数据视图 · 点击集群可查看关联服务':entryView==='office'?'运维中心 / 区域数据 · 当前暂无独立运维中心管理，展示基础库服务数据':'服务数据管理' }} <button @click="reset">清除入口筛选</button></div>
  <div v-if="entryView==='clusters'" class="base-cluster-entry"><button v-for="cluster in clusterGroups" :key="cluster.name" @click="query({...emptyFilters(),clusterName:cluster.name})">{{ cluster.name }} · {{ cluster.count }} 个服务</button></div>
  <FilterBar :value="filters" @query="query" @reset="reset" />
  <section class="base-panel base-list-panel"><div class="base-list-head"><h3>服务节点归属数据 <small>共 {{ total }} 条</small></h3><span class="base-muted">修改及历史由后端保存</span></div>
   <div v-if="cardFilter==='missing'||cardFilter==='clusters'" class="base-filter-hint">{{ cardFilter==='missing'?'当前显示：原始或校核后节点归属未识别的服务（不适用不计为缺失）':'当前按集群名称排序展示，便于核对涉及集群' }} <button @click="reset">清除筛选</button></div>
   <div v-if="selected.length" class="base-bulk-toolbar"><span>已选 {{ selected.length }} 条（当前页）</span><button v-permission="'data:edit'" @click="openBulk('check')">批量校核</button><button v-permission="'data:edit'" @click="openBulk('edit')">批量修改</button><button v-permission="'data:export'" @click="exportScope='selected';dialog='export'">导出所选记录</button><button @click="selected=[]">取消选择</button></div>
   <DataTable :rows="paged" :selected="selected" @select="select" @select-all="selectAll" @view="row=>openRecord('view',row)" @edit="row=>openRecord('edit',row)" @check="row=>openRecord('check',row)" @history="row=>{recordId=row.id;dialog='history'}" />
   <footer class="base-pagination"><span>共 {{ total }} 条 · 第 {{ page }}/{{ pages }} 页</span><label>每页条数<select v-model.number="pageSize" aria-label="每页条数"><option :value="10">10</option><option :value="20">20</option><option :value="50">50</option></select></label><button :disabled="page===1" @click="page--">上一页</button><button :disabled="page>=pages" @click="page++">下一页</button><label>跳至<input v-model.number="jump" type="number" min="1" :max="pages" aria-label="跳转页码" @keyup.enter="goPage"></label><button @click="goPage">确定</button></footer>
  </section>
  <DataModal v-if="['add','edit','view','check'].includes(dialog)" :key="dialog+recordId" :row="currentRecord" :mode="dialog" :records="records" :busy="busy" :save-error="saveError" @close="close" @save="saveRecord" @delete="dialog='delete'" />
  <ImportDialog v-if="dialog==='import'" :records="records" :busy="busy" :save-error="saveError" @close="close" @import="importRows" />
  <BulkDialog v-if="dialog==='bulk'" :rows="selectedRecords" :records="records" :mode="bulkMode" :busy="busy" :save-error="saveError" @close="close" @save="saveBulk" />
  <HistoryDialog v-if="dialog==='history'&&currentRecord" :row="currentRecord" @close="close" />
  <NodeDialog v-if="dialog==='export'" title="导出服务节点归属数据" width="520px" @close="close"><p>请选择本次导出范围：</p><div class="base-export-options"><label v-for="[scope,label,count] in [['filtered','当前筛选结果',total],['selected','已选记录',selectedRecords.length],['all','全部记录',backend.pages.baselib?.stats?.total||0]]" :key="scope"><input v-model="exportScope" type="radio" name="export-scope" :value="scope" :disabled="!count">{{ label }}（{{ count }} 条）</label></div><p class="base-muted">导出 UTF-8 CSV，包含部署类型、原始与校核后节点归属、校核状态及更新时间。</p><p v-if="saveError" role="alert" class="base-errors">{{ saveError }}</p><template #footer><button @click="close">取消</button><button class="base-primary" :disabled="exportScope==='selected'?!selectedRecords.length:!(exportScope==='all'?backend.pages.baselib?.stats?.total:total)" @click="download">确认导出</button></template></NodeDialog>
  <NodeDialog v-if="dialog==='delete'&&currentRecord" title="删除服务记录" width="520px" @close="close"><p>确认从后端演示数据中删除 {{ currentRecord.serviceId }}（{{ currentRecord.serviceName }}）？</p><p v-if="saveError" role="alert" class="base-errors">{{ saveError }}</p><template #footer><button @click="close">取消</button><button class="base-danger-button" @click="deleteRecord">确认删除</button></template></NodeDialog>
 </main>
</template>
<script setup>
import {exportPlatform,backend,refresh} from '@/services/platform'
import {computed,ref,watch,onBeforeUnmount} from 'vue'
import {useRouteQuery} from '@/composables/useOverviewNavigation'
import TopNav from '@/components/TopNav.vue'
import StatCard from '@/components/Baselib/StatCard.vue'
import FilterBar from '@/components/Baselib/FilterBar.vue'
import DataTable from '@/components/Baselib/DataTable.vue'
import DataModal from '@/components/Baselib/DataModal.vue'
import NodeDialog from '@/components/Baselib/node/NodeDialog.vue'
import ImportDialog from '@/components/Baselib/node/ImportDialog.vue'
import BulkDialog from '@/components/Baselib/node/BulkDialog.vue'
import HistoryDialog from '@/components/Baselib/node/HistoryDialog.vue'
import {loadRecords,storeRecords,validateRecord,changedRecord} from '@/components/Baselib/node/model'
const records=ref([]),loadError=ref(''),notice=ref(''),saveError=ref(''),busy=ref(false)
async function reload(){try{const data=await refresh('baselib',{page:page.value,limit:pageSize.value,filters:{...filters.value,card:cardFilter.value}});if(data){records.value=loadRecords();page.value=data.pages.baselib.paging.page;loadError.value=''}}catch(e){loadError.value=e.message}}
const emptyFilters=()=>({clusterName:'',serviceId:'',serviceName:'',region:'',placementMode:'',originalNode:'',verifiedNode:'',checkStatus:'',updatedDate:''})
const filters=ref(emptyFilters()),cardFilter=ref('all'),page=ref(1),pageSize=ref(10),jump=ref(1),selected=ref([])
const dialog=ref(''),recordId=ref(null),bulkMode=ref('edit'),exportScope=ref('filtered')
const currentRecord=computed(()=>records.value.find(r=>r.id===recordId.value)||null)
const selectedRecords=computed(()=>records.value.filter(r=>selected.value.includes(r.id)))
const filtered=computed(()=>records.value),total=computed(()=>backend.pages.baselib?.paging?.total||0)
const pages=computed(()=>Math.max(1,Math.ceil(total.value/pageSize.value))),paged=computed(()=>records.value)
watch([page,pageSize],()=>{selected.value=[];if(page.value>pages.value)page.value=pages.value;jump.value=page.value})
watch(pageSize,()=>{page.value=1})
watch(pages,value=>{if(page.value>value)page.value=value})
function goPage(){if(!Number.isInteger(jump.value)||jump.value<1||jump.value>pages.value){notice.value=`请输入 1 到 ${pages.value} 的整数页码`;jump.value=page.value;return}page.value=jump.value}
function query(value){filters.value={...value};cardFilter.value='all';page.value=1;selected.value=[];syncRoute(value)}
function reset(){query(emptyFilters())}
function cardClicked(key){filters.value=emptyFilters();cardFilter.value=key;if(key==='checked')filters.value.checkStatus='已校核';if(key==='pending')filters.value.checkStatus='待校核';page.value=1;selected.value=[];syncRoute({...filters.value,view:key==='clusters'?'clusters':'services',card:key})}
function select(id,checked){selected.value=checked?[...new Set([...selected.value,id])]:selected.value.filter(v=>v!==id)}
function selectAll(checked){selected.value=checked?paged.value.map(r=>r.id):[]}
function openRecord(mode,row){saveError.value='';recordId.value=row?.id||null;dialog.value=mode}
function openImport(){saveError.value='';dialog.value='import'}
function openBulk(mode){saveError.value='';bulkMode.value=mode;dialog.value='bulk'}
function close(){dialog.value='';saveError.value=''}
async function commit(next,message){busy.value=true;saveError.value='';try{if(loadError.value)throw new Error('本地数据加载异常，未覆盖原有数据');records.value=await storeRecords(next);notice.value=message;return true}catch(e){saveError.value=e.name==='QuotaExceededError'?'浏览器存储空间不足，修改未保存':e.message;return false}finally{busy.value=false}}
async function saveRecord(data,actor){const errors=validateRecord(data,records.value,currentRecord.value?.id);if(errors.length){saveError.value=errors.join('；');return}const mode=dialog.value;const row=changedRecord(currentRecord.value,data,mode==='add'?'新增':mode==='check'?'节点归属校核':'编辑',actor,data.notes);const next=mode==='add'?[row,...records.value]:records.value.map(r=>r.id===row.id?row:r);if(await commit(next,`${mode==='add'?'新增':mode==='check'?'校核':'编辑'}成功，列表和统计已更新（后端已保存）`)){selected.value=[];close();if(mode==='add')reset()}}
async function saveBulk(rows,actor,remark){for(const row of rows){const errors=validateRecord(row,records.value,row.id);if(errors.length){saveError.value=`${row.serviceId}：${errors.join('；')}`;return}}const updates=new Map(rows.map(row=>[row.id,changedRecord(records.value.find(r=>r.id===row.id),row,bulkMode.value==='check'?'批量校核':'批量修改',actor,remark)]));if(await commit(records.value.map(r=>updates.get(r.id)||r),`已更新 ${updates.size} 条记录（后端已保存）`)){selected.value=[];close()}}
async function importRows(rows,done){const current=[...records.value],next=[];for(const row of rows){const errors=validateRecord(row,[...current,...next],null,true);if(errors.length){saveError.value=`导入前重新校验失败：${row.serviceId}，${errors.join('；')}。请重新选择文件。`;return}next.push(changedRecord(null,row,'批量导入','演示操作员','CSV 导入'))}if(await commit([...next,...current],`成功导入 ${next.length} 条有效记录（后端已保存）`)){reset();done(next.length)}}
const exportRows=computed(()=>exportScope.value==='all'?records.value:exportScope.value==='selected'?selectedRecords.value:filtered.value)
async function download(){try{await exportPlatform('baselib',exportRows.value,`集群服务节点归属-${exportScope.value}.csv`,exportScope.value==='selected'?{}:{filters:exportScope.value==='all'?{}:{...filters.value,card:cardFilter.value}});notice.value=`已导出${exportScope.value==='all'?'全部':exportScope.value==='selected'?'选中':'筛选'}记录`;close()}catch(e){saveError.value=e.message}}
async function deleteRecord(){if(await commit(records.value.filter(r=>r.id!==recordId.value),'记录已从后端归档')){selected.value=[];close()}}
const entryView=ref('')
const clusterGroups=computed(()=>backend.pages.baselib?.clusterGroups||[])
const routeKeys=[...Object.keys(emptyFilters()),'view','card']
const syncRoute=useRouteQuery(routeKeys,q=>{filters.value={...emptyFilters(),...Object.fromEntries(Object.keys(emptyFilters()).map(k=>[k,q[k]||'']))};entryView.value=['office','clusters','services'].includes(q.view)?q.view:'';cardFilter.value=q.view==='clusters'?'clusters':['all','missing','checked','pending'].includes(q.card)?q.card:'all';page.value=1;selected.value=[]})
let timer
watch([page,pageSize,filters,cardFilter],()=>{clearTimeout(timer);timer=setTimeout(reload,80)},{deep:true})
watch(()=>backend.pages.baselib,data=>{if(data)records.value=loadRecords()})
onBeforeUnmount(()=>clearTimeout(timer))
reload()
</script>
<style src="../components/Baselib/node/baselib-node.css"></style>

<style scoped>.base-cluster-entry{display:flex;flex-wrap:wrap;gap:8px}.base-cluster-entry button{border:1px solid #285c7e;border-radius:4px;background:#132d48;color:#bfe7fc;padding:6px 10px;cursor:pointer}</style>
