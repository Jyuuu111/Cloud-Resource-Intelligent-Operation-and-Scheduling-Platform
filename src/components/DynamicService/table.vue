<template>
  <div class="bg-blue-900/30 rounded-lg shadow-lg overflow-hidden border border-blue-500/20 card ds-restored-risk">
    <!-- 保留原有风险服务筛选、字段及详情布局 -->
    <div
      class="p-4 border-b border-blue-800/50 flex justify-between items-center cursor-pointer bg-blue-800/20"
      @click="toggleTable"
    >
      <h3 class="text-blue-300 font-semibold flex items-center">
        <i class="fa fa-list-ul mr-2 text-cyan-400"></i>风险服务详情
      </h3>
      <i
        class="fa fa-chevron-down text-blue-400 transition-transform duration-300"
        :style="{ transform: isExpanded ? 'rotate(180deg)' : 'rotate(0)' }"
      ></i>
    </div>

    <!-- 查询区域：演示域、资源园区、资源分区、集群名称、服务资产编号、服务编号、服务名称、风险等级 -->
    <div v-show="isExpanded" class="p-3 border-b border-blue-800/50 bg-blue-800/10" @keydown.enter.prevent="searchUsers">
      <div class="flex items-center gap-4 flex-wrap">
        <!-- 所属分区（资源域、园区、分区层级） -->
        <div class="flex items-center">
          <label class="text-blue-200 mr-2">所属分区:</label>

          <select
            v-model="filterOptions.domain"
            class="bg-blue-900/50 border border-blue-500/30 rounded px-2 py-1 text-blue-100 text-sm mr-2"
            @change="onDomainChange"
          >
            <option value="">演示域</option>
            <option v-for="domain in domains" :key="domain" :value="domain">
              {{ domain }}
            </option>
          </select>

          <select
            v-model="filterOptions.campus"
            class="bg-blue-900/50 border border-blue-500/30 rounded px-2 py-1 text-blue-100 text-sm mr-2"
            :disabled="!filterOptions.domain"
            @change="onCampusChange"
          >
            <option value="">资源园区</option>
            <option v-for="campus in campuses" :key="campus" :value="campus">
              {{ campus }}
            </option>
          </select>

          <select
            v-model="filterOptions.zone"
            class="bg-blue-900/50 border border-blue-500/30 rounded px-2 py-1 text-blue-100 text-sm"
            :disabled="!filterOptions.campus"
          >
            <option value="">分区</option>
            <option v-for="zone in zones" :key="zone" :value="zone">
              {{ zone }}
            </option>
          </select>
        </div>

        <!-- 集群名称 -->
        <div class="flex items-center">
          <label class="text-blue-200 mr-2">集群名称:</label>
          <select
            v-model="filterOptions.clusterName"
            class="bg-blue-900/50 border border-blue-500/30 rounded px-2 py-1 text-blue-100 text-sm"
          >
            <option value="">全部</option>
            <option v-for="cluster in uniqueClusters" :key="cluster" :value="cluster">
              {{ cluster }}
            </option>
          </select>
        </div>

        <!-- 服务资产编号 -->
        <div class="flex items-center">
          <label class="text-blue-200 mr-2">服务资产编号:</label>
          <input
            v-model="filterOptions.assetId"
            type="text"
            placeholder="请输入服务资产编号"
            class="bg-blue-900/50 border border-blue-500/30 rounded px-2 py-1 text-blue-100 text-sm"
          />
        </div>

        <!-- 服务编号 -->
        <div class="flex items-center">
          <label class="text-blue-200 mr-2">服务编号:</label>
          <input
            v-model="filterOptions.serviceId"
            type="text"
            placeholder="请输入服务编号"
            class="bg-blue-900/50 border border-blue-500/30 rounded px-2 py-1 text-blue-100 text-sm"
          />
        </div>

        <!-- 服务名称 -->
        <div class="flex items-center">
          <label class="text-blue-200 mr-2">服务名称:</label>
          <input
            v-model="filterOptions.serviceName"
            type="text"
            placeholder="请输入服务名称"
            class="bg-blue-900/50 border border-blue-500/30 rounded px-2 py-1 text-blue-100 text-sm"
          />
        </div>

        <!-- 风险等级 -->
        <div class="flex items-center">
          <label class="text-blue-200 mr-2">风险等级:</label>
          <select
            v-model="filterOptions.riskLevel"
            class="bg-blue-900/50 border border-blue-500/30 rounded px-2 py-1 text-blue-100 text-sm"
          >
            <option value="">全部</option>
            <option value="低风险">低风险</option>
            <option value="中风险">中风险</option>
            <option value="高风险">高风险</option>
          </select>
        </div>

        <button
          class="px-3 py-1 bg-cyan-500/20 text-cyan-300 rounded text-sm hover:bg-cyan-500/30 transition-colors"
          @click="searchUsers"
        >
          <i class="fa fa-search mr-1"></i>查询
        </button>

        <!-- 明细导出：有勾选→导出勾选；无勾选→导出筛选全部 -->
        <button
          class="px-3 py-1 bg-purple-500/20 text-purple-200 rounded text-sm hover:bg-purple-500/30 transition-colors"
          v-permission="'data:export'" @click="exportDetails"
          :disabled="totalServices === 0"
          :class="{ 'opacity-50 cursor-not-allowed': totalServices === 0 }"
          :title="selectedCountInFilter > 0 ? '导出勾选数据' : '导出筛选后全部数据'"
        >
          <i class="fa fa-download mr-1"></i>明细导出
        </button>

        <button
          class="px-3 py-1 bg-gray-500/20 text-gray-300 rounded text-sm hover:bg-gray-500/30 transition-colors"
          @click="resetFilter"
        >
          重置
        </button>
      </div>
    </div>

    <!-- 表格内容：演示域、资源园区、资源分区、集群名称、服务资产编号、服务编号、服务名称、部署方式、风险等级、负载偏斜度、操作 -->
    <div
      class="overflow-x-auto" v-show="isExpanded"
      :style="{
        maxHeight: isExpanded ? '300px' : '0',
        opacity: isExpanded ? '1' : '0',
        padding: isExpanded ? '4px' : '0'
      }"
    >
      <div class="table-container">
        <table class="min-w-full divide-y divide-blue-800/50 text-sm w-full">
          <thead class="bg-blue-800/50">
            <tr>
              <!-- 勾选列：表头=全选筛选结果（当前页） -->
              <th class="px-3 py-2 text-left font-medium text-cyan-300 w-[90px]">
                <label class="flex items-center gap-2 select-none" title="全选/全不选 当前筛选结果（当前页）">
                  <input
                    ref="selectAllRef"
                    class="accent-cyan-400"
                    type="checkbox"
                    :checked="allFilteredSelected"
                    :disabled="totalServices === 0"
                    @change="toggleSelectAllFiltered($event.target.checked)"
                  />
                  <span class="text-xs">全部</span>
                </label>
              </th>

              <th class="px-3 py-2 text-left font-medium text-cyan-300">资源域</th>
              <th class="px-3 py-2 text-left font-medium text-cyan-300">资源园区</th>
              <th class="px-3 py-2 text-left font-medium text-cyan-300">资源分区</th>
              <th class="px-3 py-2 text-left font-medium text-cyan-300">集群名称</th>
              <th class="px-3 py-2 text-left font-medium text-cyan-300">服务资产编号</th>
              <th class="px-3 py-2 text-left font-medium text-cyan-300">服务编号</th>
              <th class="px-3 py-2 text-left font-medium text-cyan-300">服务名称</th>
              <th class="px-3 py-2 text-left font-medium text-cyan-300">部署方式</th>
              <th class="px-3 py-2 text-left font-medium text-cyan-300">风险等级</th>
              <th class="px-3 py-2 text-left font-medium text-cyan-300" title="按所属集群历史采样引用风险，不代表服务自身或未来风险">
                预警负载偏斜度(%)
              </th>
              <th class="px-3 py-2 text-left font-medium text-cyan-300">操作</th>
            </tr>
          </thead>

          <tbody class="bg-blue-900/20 divide-y divide-blue-800/30">
            <tr
              v-for="user in pagedUsers"
              :key="user.id"
              :class="{ 'bg-red-500/5': user.riskLevel !== '低风险' }"
            >
              <!-- 勾选框 -->
              <td class="px-3 py-2">
                <input
                  class="accent-cyan-400"
                  type="checkbox"
                  :checked="isSelected(user.id)"
                  @change="toggleSelect(user.id, $event.target.checked)"
                />
              </td>

              <td class="px-3 py-2 text-blue-100">{{ user.domain }}</td>
              <td class="px-3 py-2 text-blue-100">{{ user.campus }}</td>
              <td class="px-3 py-2 text-blue-100">{{ user.zone }}</td>

              <td class="px-3 py-2 text-blue-100">
                {{ user.clusterName }}
                <span class="text-xs px-1 rounded ml-1" :class="areaTypeMap[user.areaType]?.class || 'bg-blue-500/20'">
                  {{ areaTypeMap[user.areaType]?.label || '未知' }}
                </span>
              </td>

              <td class="px-3 py-2 text-blue-100 font-mono">{{ user.assetId }}</td>
              <td class="px-3 py-2 text-blue-100 font-mono">{{ user.serviceId }}</td>

              <td class="px-3 py-2 text-blue-100">
                <i
                  class="mr-1"
                  :class="user.serviceType === '开发服务' ? 'fa fa-user-o text-green-400' : 'fa fa-building-o text-orange-400'"
                ></i>
                {{ user.serviceName }}
              </td>

              <td class="px-3 py-2 text-blue-100">
                <span
                  class="px-2 py-0.5 inline-flex text-xs rounded-full"
                  :class="{
                    'bg-sky-500/20 text-sky-300': user.placementMode === '单节点',
                    'bg-emerald-500/20 text-emerald-300': user.placementMode === '多节点分片',
                    'bg-violet-500/20 text-violet-300': user.placementMode === '多节点副本'
                  }"
                >
                  {{ user.placementMode }}
                </span>
                <span v-if="user.placementMode === '单节点'" class="ml-1 text-xs text-blue-300">
                  ({{ user.node || '未识别' }}节点)
                </span>
              </td>

              <td class="px-3 py-2">
                <span
                  class="px-2 py-0.5 inline-flex text-xs rounded-full"
                  :class="{
                    'bg-green-500/20 text-green-400': user.riskLevel === '低风险',
                    'bg-orange-500/20 text-orange-400': user.riskLevel === '中风险',
                    'bg-red-500/20 text-red-400': user.riskLevel === '高风险'
                  }"
                >
                  {{ user.riskLevel }}
                </span>
              </td>

              <td class="px-3 py-2 text-blue-100 font-mono">
                {{ formatBalance(user) }}
              </td>

              <td class="px-3 py-2">
                <button
                  class="px-3 py-1 bg-blue-500/20 text-blue-300 rounded text-sm hover:bg-blue-500/30 transition-colors"
                  @click="viewDetail(user)"
                >
                  查看详情
                </button>
              </td>
            </tr>

            <tr v-if="pagedUsers.length === 0">
              <td colspan="12" class="px-3 py-6 text-center text-blue-200">暂无数据（请调整筛选条件）</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- 分页控件 -->
    <div
      class="px-4 py-3 border-t border-blue-800/50 bg-blue-800/20 flex items-center justify-between" v-show="isExpanded"
      :style="{
        maxHeight: isExpanded ? '60px' : '0',
        opacity: isExpanded ? '1' : '0',
        overflow: 'hidden'
      }"
    >
      <div class="text-sm text-blue-200">显示 {{ pageRange.start }} 至 {{ pageRange.end }} 条，共 {{ totalServices }} 条</div>
      <div class="flex space-x-2">
        <button
          class="px-3 py-1 border border-blue-500/30 rounded text-sm text-blue-200"
          :disabled="currentPage === 1"
          @click="changePage(currentPage - 1)"
        >
          上一页
        </button>

        <button
          v-for="page in totalPages"
          :key="page"
          class="px-3 py-1 rounded text-sm"
          :class="{
            'border border-blue-400 bg-blue-600/50 text-white': currentPage === page,
            'border border-blue-500/30 text-blue-200': currentPage !== page
          }"
          @click="changePage(page)"
        >
          {{ page }}
        </button>

        <button
          class="px-3 py-1 border border-blue-500/30 rounded text-sm text-blue-200"
          :disabled="currentPage === totalPages"
          @click="changePage(currentPage + 1)"
        >
          下一页
        </button>
      </div>
    </div>
  </div>

  <!-- 详情弹窗（以服务为主 + 集群对比 + 按部署方式调整曲线数） -->
  <Teleport to="body"><div v-if="showDetailModal" class="ds-risk-original-modal fixed inset-0 bg-black/50 flex items-center justify-center z-50" role="dialog" aria-modal="true" aria-label="风险服务详情">
    <div class="bg-blue-900/90 border border-blue-500/30 rounded-lg shadow-xl w-11/12 max-w-5xl max-h-[90vh] overflow-y-auto">
      <div class="p-6">
        <div class="flex justify-between items-center mb-4">
          <h3 class="text-xl font-semibold text-cyan-300">
            服务详情：{{ selectedUser.serviceName }}（{{ selectedUser.serviceId }}）
          </h3>
          <button @click="closeDetailModal" aria-label="关闭风险服务详情" class="text-gray-400 hover:text-white">
            <i class="fa fa-times"></i>
          </button>
        </div>

        <p class="text-blue-300 mb-4">前端演示数据 · 非真实采集或模型预测结果</p>
        <!-- 服务优先信息 + 集群对比 -->
        <div class="grid grid-cols-1 lg:grid-cols-2 gap-4 mb-6">
          <!-- 服务优先 -->
          <div class="p-4 bg-blue-800/30 rounded-lg">

            <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
              <div class="flex">
                <span class="text-blue-300 w-28">服务编号:</span>
                <span class="text-white font-mono">{{ selectedUser.serviceId }}</span>
              </div>

              <div class="flex">
                <span class="text-blue-300 w-28">服务名称:</span>
                <span class="text-white">{{ selectedUser.serviceName }}</span>
              </div>

               <div class="flex">
                <span class="text-blue-300 w-28">域/园区/分区:</span>
                <span class="text-white">
                  {{ selectedUser.domain }} / {{ selectedUser.campus }} / {{ selectedUser.zone }}
                </span>
              </div>



              <div class="flex">
                <span class="text-blue-300 w-28">集群名称:</span>
                <span class="text-white">{{ selectedUser.clusterName }}</span>
              </div>

              <div class="flex">
                <span class="text-blue-300 w-28">服务资产编号:</span>
                <span class="text-white font-mono">{{ selectedUser.assetId }}</span>
              </div>

              <div class="flex">
                <span class="text-blue-300 w-28">部署方式:</span>
                <span class="text-white">
                  {{ selectedUser.placementMode }}
                  <span v-if="selectedUser.placementMode === '单节点'">（{{ selectedUser.node || '未识别' }}节点）</span>
                </span>
              </div>

              <div class="flex">
                <span class="text-blue-300 w-28">风险等级:</span>
                <span class="text-white">
                  <span
                    class="px-2 py-0.5 inline-flex text-xs rounded-full"
                    :class="{
                      'bg-green-500/20 text-green-400': selectedUser.riskLevel === '低风险',
                      'bg-orange-500/20 text-orange-400': selectedUser.riskLevel === '中风险',
                      'bg-red-500/20 text-red-400': selectedUser.riskLevel === '高风险'
                    }"
                  >
                    {{ selectedUser.riskLevel }}
                  </span>
                </span>
              </div>

              <div class="flex items-start">
                <span class="text-blue-300 w-28">预警负载偏斜度:</span>
                <span class="text-white">
                  <span class="font-mono">{{ getBalanceValueStr(selectedUser) }}%</span>
                  <span class="ml-2 text-xs text-blue-200">（{{ getBalanceNote(selectedUser) }}）</span>
                </span>
              </div>


            </div>
          </div>

          <!-- 集群对比 -->
          <div class="p-4 bg-blue-800/30 rounded-lg">
            <h4 class="text-lg font-medium text-blue-200 mb-3">同集群对比</h4>

            <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
              <div class="flex">
                <span class="text-blue-300 w-28">集群服务数:</span>
                <span class="text-white">{{ clusterStats.count }}</span>
              </div>

              <div class="flex">
                <span class="text-blue-300 w-28">当前排名:</span>
                <span class="text-white">
                  {{ clusterStats.rank }}/{{ clusterStats.count }}
                  <span class="ml-2 text-xs text-blue-200">（Top {{ clusterStats.topPercent }}%）</span>
                </span>
              </div>

              
            </div>
          </div>
        </div>

        <!-- 可视化：按部署方式决定曲线条数 -->
        <div class="mb-6 p-4 bg-blue-800/30 rounded-lg">
          <h4 class="text-lg font-medium text-blue-200 mb-3">
            最新观测日响应时延参考（{{ selectedUser.placementMode }}：{{ chartLineHint }}）
          </h4>
          <div class="h-64">
            <canvas ref="latencyChart"></canvas>
          </div>
        </div>
      </div>
    </div>
  </div>
  </Teleport>
</template>

<script setup>
import {exportPlatform,page,backend,refresh,catalog} from '@/services/platform'
import { ref, computed, watch, nextTick, reactive, onMounted, onBeforeUnmount } from 'vue';
import Chart from 'chart.js/auto';

const emit = defineEmits(['summary']);
// 状态管理
const isExpanded = ref(false);
const currentPage = ref(1);
const pageSize = ref(6);

// 资源层级选项
const domains = ref(['演示域']);
const campuses = ref([]);
const zones = ref([]);

// 表头全选 ref（用于 indeterminate 半选态）
const selectAllRef = ref(null);

// 勾选集合（跨页保留；查询/重置清空）
const selectedIds = reactive(new Set());

// 过滤选项（按你要求的顺序）
const filterOptions = ref({
  domain: '',
  campus: '',
  zone: '',
  clusterName: '',
  assetId: '',
  serviceId: '',
  serviceName: '',
  riskLevel: ''
});

const searchQuery = ref({
  domain: '',
  campus: '',
  zone: '',
  clusterName: '',
  assetId: '',
  serviceId: '',
  serviceName: '',
  riskLevel: ''
});

// 详情弹窗
const showDetailModal = ref(false);
const selectedUser = ref(null);
const latencyChart = ref(null);
let chartInstance = null;

// 区域类型映射
const areaTypeMap = {
  online: { label: '在线业务区', class: 'bg-blue-500/20' },
  data: { label: '数据服务区', class: 'bg-yellow-500/20' },
  batch: { label: '批处理业务区', class: 'bg-purple-500/20' }
};

/**
 * 集群节点归属负载偏斜度（示例）
 * 实际项目建议后端下发：clusterName -> {A,B,C}
 */
// 原始服务数据（演示）
const userDataRaw = ref(page('dynamic').riskServices);

// 增强数据：加入 domain/campus/zone
const userData = computed(() => {
  return userDataRaw.value.map((u) => {
    const domain=u.domain||'演示域',campus=u.campus||'星云资源园区',zone=u.region||u.zone||'';
    return { ...u, domain, campus, zone };
  });
});

watch(()=>backend.pages.dynamic?.riskSummary, value=>emit('summary',value||{low:0,medium:0,high:0}),{immediate:true,deep:true});

// 资源园区列表
const getCampusesByDomain = domain => domain==='演示域'?['星云资源园区']:[];
const getZonesByCampus = campus => campus==='星云资源园区'?[...new Set(catalog.clusters.map(s=>s.region))]:[];

// 演示域变化
const onDomainChange = () => {
  filterOptions.value.campus = '';
  filterOptions.value.zone = '';
  campuses.value = getCampusesByDomain(filterOptions.value.domain);
  zones.value = [];
};

// 资源园区变化
const onCampusChange = () => {
  filterOptions.value.zone = '';
  zones.value = getZonesByCampus(filterOptions.value.campus);
};

// 集群去重
const uniqueClusters=computed(()=>catalog.clusters.map(s=>s.name));

// ===== 预警负载偏斜度口径（单节点引用集群节点归属；三节点测算）=====
const getBalanceValue = u => Number.isFinite(Number(u?.balanceDegree))?Number(u.balanceDegree):0;
const getBalanceValueStr = u => u?.balanceDegree==null?'暂无':getBalanceValue(u).toFixed(1);
const getBalanceNote = () => '集群历史采样引用，非服务自身或未来预测';
const formatBalance = u => `${getBalanceValueStr(u)} (${getBalanceNote(u)})`;

// ===== 筛选后的全部数据（保持按预警负载偏斜度降序）=====
const allFilteredUsers=computed(()=>userData.value);
const totalServices=computed(()=>backend.pages.dynamic?.paging?.total||0);
const totalPages=computed(()=>Math.max(1,Math.ceil(totalServices.value/pageSize.value)));
const pagedUsers=computed(()=>userData.value);

const pageRange = computed(() => {
  if (totalServices.value === 0) return { start: 0, end: 0 };
  const start = (currentPage.value - 1) * pageSize.value + 1;
  const end = Math.min(currentPage.value * pageSize.value, totalServices.value);
  return { start, end };
});

// ===== 勾选逻辑：全选=当前页（当前页）=====
const isSelected = (id) => selectedIds.has(id);

const toggleSelect = (id, checked) => {
  if (checked) selectedIds.add(id);
  else selectedIds.delete(id);
};

const selectedCountInFilter = computed(() => {
  if (totalServices.value === 0) return 0;
  let cnt = 0;
  allFilteredUsers.value.forEach((u) => {
    if (selectedIds.has(u.id)) cnt += 1;
  });
  return cnt;
});

const allFilteredSelected = computed(() => {
  if (totalServices.value === 0) return false;
  return allFilteredUsers.value.every((u) => selectedIds.has(u.id));
});

const toggleSelectAllFiltered = (checked) => {
  if (checked) {
    allFilteredUsers.value.forEach((u) => selectedIds.add(u.id));
  } else {
    allFilteredUsers.value.forEach((u) => selectedIds.delete(u.id));
  }
};

// 半选态
watch([selectedCountInFilter, allFilteredSelected, totalServices], () => {
  if (!selectAllRef.value) return;
  const hasSome = selectedCountInFilter.value > 0;
  const all = allFilteredSelected.value;
  selectAllRef.value.indeterminate = hasSome && !all;
});

// 清空勾选
const clearSelection = () => {
  selectedIds.clear();
};

// 展开/收起
const toggleTable = () => {
  isExpanded.value = !isExpanded.value;
  if (isExpanded.value) currentPage.value = 1;
};

// 切页
const changePage = (page) => {
  if (page >= 1 && page <= totalPages.value) currentPage.value = page;
};

// ===== 详情：同集群统计（辅助处置）=====
const clusterStats=computed(()=>{const stats=selectedUser.value?.clusterStats||{count:0,rank:0};return {...stats,topPercent:stats.count?Math.round(stats.rank/stats.count*100):0}});
const chartLineHint=computed(()=>selectedUser.value?.placementMode==='单节点'&&['A','B','C'].includes(selectedUser.value?.node)?'1条集群节点响应时延参考线':'3条集群节点响应时延参考线');

// ===== 图表：按部署方式决定线条数 =====
const buildDatasetsByWiring = () => {
 const u=selectedUser.value;if(!u)return [];
 const keys=u.placementMode==='单节点'&&['A','B','C'].includes(u.node)?[u.node]:['A','B','C'];
 return keys.map((p,i)=>({label:`${p}节点集群响应时延参考 (ms)`,data:u.latencySeries?.[p]||[],borderColor:['#38bdf8','#86efac','#f87171'][i],borderWidth:3,tension:.4,fill:false}));
};

const createLatencyChart = () => {
  if (!latencyChart.value || !selectedUser.value) return;

  if (chartInstance) chartInstance.destroy();

  // 标签一致
  const hours = Array.from({ length: 24 }, (_, i) => `${i}:00`);
  const datasets = buildDatasetsByWiring();

  chartInstance = new Chart(latencyChart.value, {
    type: 'line',
    data: { labels: hours, datasets },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { labels: { color: '#cbd5e1' } },
        tooltip: {
          mode: 'index',
          intersect: false,
          callbacks: {
            label: function (context) {
              let label = context.dataset.label || '';
              if (label) label += ': ';
              if (context.parsed.y !== null) label += Number(context.parsed.y).toFixed(2) + ' ms';
              return label;
            }
          }
        }
      },
      scales: {
        x: { grid: { color: 'rgba(255, 255, 255, 0.1)' }, ticks: { color: '#94a3b8', maxRotation: 45, minRotation: 45 } },
        y: { grid: { color: 'rgba(255, 255, 255, 0.1)' }, ticks: { color: '#94a3b8' }, title: { display: true, text: '响应时延 (ms)', color: '#94a3b8' } }
      }
    }
  });
};

// 查看详情
const viewDetail = (user) => {
  selectedUser.value = user;
  showDetailModal.value = true;
};

// 关闭详情
const closeDetailModal = () => {
  showDetailModal.value = false;
  selectedUser.value = null;
  if (chartInstance) {
    chartInstance.destroy();
    chartInstance = null;
  }
};

let previousOverflow = '';
const onEscape = event => { if (event.key === 'Escape' && showDetailModal.value) closeDetailModal(); };
onMounted(() => document.addEventListener('keydown', onEscape));
onBeforeUnmount(() => { document.removeEventListener('keydown', onEscape); if(showDetailModal.value) document.body.style.overflow = previousOverflow; if(chartInstance) chartInstance.destroy(); });
watch(showDetailModal, open => { if(open){previousOverflow = document.body.style.overflow;document.body.style.overflow='hidden';}else{document.body.style.overflow=previousOverflow;} });

// 监听弹窗：打开时绘图；切换服务时重绘
watch(showDetailModal, (newVal) => {
  if (newVal) nextTick(() => createLatencyChart());
});

watch(selectedUser, (u) => {
  if (showDetailModal.value && u) nextTick(() => createLatencyChart());
});

// 查询（查询后清空勾选）
const searchUsers = () => {
  searchQuery.value = { ...filterOptions.value };
  currentPage.value = 1;
  clearSelection();
};

// 重置
const resetFilter = () => {
  filterOptions.value = {
    domain: '',
    campus: '',
    zone: '',
    clusterName: '',
    assetId: '',
    serviceId: '',
    serviceName: '',
    riskLevel: ''
  };

  searchQuery.value = {
    domain: '',
    campus: '',
    zone: '',
    clusterName: '',
    assetId: '',
    serviceId: '',
    serviceName: '',
    riskLevel: ''
  };

  campuses.value = [];
  zones.value = [];
  currentPage.value = 1;
  clearSelection();
};

// ===== 导出：有勾选→导出勾选；无勾选→导出筛选全部 =====
const escapeCSV = (val) => {
  if (val === null || val === undefined) return '';
  const s = String(val);
  const needQuote = s.includes(',') || s.includes('"') || s.includes('\n') || s.includes('\r');
  const escaped = s.replace(/"/g, '""');
  return needQuote ? `"${escaped}"` : escaped;
};

const exportDetails=async()=>{try{const rows=selectedCountInFilter.value>0?allFilteredUsers.value.filter(r=>selectedIds.has(r.id)):allFilteredUsers.value;await exportPlatform('riskServices',rows,'风险服务明细.csv',selectedCountInFilter.value?{}:{filters:searchQuery.value})}catch(e){window.alert(e.message)}};
let reloadTimer;
watch([currentPage,pageSize,searchQuery],()=>{clearTimeout(reloadTimer);reloadTimer=setTimeout(async()=>{try{const data=await refresh('dynamic',{page:currentPage.value,limit:pageSize.value,filters:searchQuery.value});if(data){userDataRaw.value=page('dynamic').riskServices;currentPage.value=data.pages.dynamic.paging.page;clearSelection()}}catch(e){window.alert(e.message)}},80)},{deep:true,immediate:true});
watch(()=>backend.pages.dynamic,value=>{if(value)userDataRaw.value=page('dynamic').riskServices});
onBeforeUnmount(()=>clearTimeout(reloadTimer));
</script>

<style scoped>
.ds-restored-risk{flex-shrink:0;color:#dbeafe}
.ds-restored-risk input:not([type=checkbox]),.ds-restored-risk select{width:auto;max-width:190px}
.ds-restored-risk table{min-width:1400px;white-space:nowrap}
.ds-restored-risk .table-container{overflow:auto;max-height:300px}
.ds-risk-original-modal{position:fixed;inset:0;z-index:1500;background:rgba(3,11,24,.82);display:flex;align-items:center;justify-content:center;color:#dbeafe;font-family:'Microsoft YaHei',sans-serif}
.ds-risk-original-modal>div{background:#112840;width:92vw;max-width:1100px;max-height:90vh;overflow:auto;border:1px solid #247396;border-radius:8px}
.ds-risk-original-modal button{color:#dbeafe;cursor:pointer}
.ds-risk-original-modal .h-64{height:256px}

.table-container {
  max-height: 200px;
  overflow-y: auto;
}

/* 滚动条美化 */
.table-container::-webkit-scrollbar {
  width: 6px;
  height: 6px;
}

.table-container::-webkit-scrollbar-track {
  background: #1e293b;
}

.table-container::-webkit-scrollbar-thumb {
  background: #38bdf8;
  border-radius: 3px;
}

/* 卡片样式 */
.card {
  background-color: #1e293b;
  background-image: linear-gradient(rgba(255, 255, 255, 0.02) 1px, transparent 1px),
    linear-gradient(90deg, rgba(255, 255, 255, 0.02) 1px, transparent 1px);
  background-size: 20px 20px;
  border: 1px solid rgba(56, 189, 248, 0.2);
  box-shadow: 0 0 10px rgba(14, 165, 233, 0.1);
  width: 100%;
}
</style>
