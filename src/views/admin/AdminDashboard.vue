<template>
  <section class="dashboard-page">
    <div v-if="loading" class="state-card">加载管理概览...</div>
    <div v-else-if="error" class="state-card error">
      <strong>管理概览加载失败</strong>
      <span>{{ error }}</span>
      <button type="button" @click="loadDashboard">重试</button>
    </div>
    <template v-else>
      <div class="status-grid">
        <article v-for="card in statusCards" :key="card.label" class="metric-card" :style="{cursor:card.target?'pointer':'default'}" :tabindex="card.target?0:-1" @click="card.target&&go(card.target)" @keydown.enter="card.target&&go(card.target)">
          <div class="metric-heading"><span>{{ card.label }}</span><i v-if="card.target" class="fa fa-arrow-right"></i></div>
          <strong :class="[`text-${card.status}`, {'metric-number':typeof card.value==='number'||/^\d+$/.test(String(card.value))}]">{{ card.value }}</strong><span class="metric-caption">{{ card.target ? '查看相关业务' : '当前运行状态' }}</span>
        </article>
      </div>

      <section class="panel">
        <div class="panel-head">
          <div><span class="section-eyebrow">CONFIGURATION</span><h2>当前配置</h2></div>
          <AdminPageActions><button type="button" class="ghost" @click="loadDashboard">刷新</button></AdminPageActions>
        </div>
        <div class="config-list">
          <button
            v-for="item in dashboard.quickLinks"
            :key="item.title"
            type="button"
            class="config-row"
            @click="go(item.target)"
          >
            <div>
              <strong>{{ item.title }}</strong>
              <span>{{ item.description }}</span>
            </div>
            <div class="config-value"><em>{{ item.value }}</em><i class="fa fa-chevron-right"></i></div>
          </button>
        </div>
      </section>

      <section class="panel">
        <div class="panel-head">
          <div><span class="section-eyebrow">ACTIVITY</span><h2>最近记录</h2></div>
        </div>
        <div class="recent-grid">
          <div v-for="group in recentGroups" :key="group.title" class="recent-list">
            <h3>{{ group.title }}</h3>
            <div v-if="!group.items.length" class="empty-line">暂无记录</div>
            <button type="button" v-for="item in group.items" :key="item.title + item.time" class="recent-item" :disabled="!auth.can('audit:view')" @click="openRecent(item)">
              <strong>{{ item.title }}</strong>
              <span>{{ item.time }} · {{ item.operator }}</span>
            </button>
          </div>
        </div>
      </section>
    </template>
  </section>
</template>

<script setup>
import AdminPageActions from '@/components/admin/AdminPageActions.vue'
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { getAdminDashboard } from '@/api/adminDashboard'

const router = useRouter(), auth = useAuthStore()
const statusCards = computed(() => dashboard.value.statusCards.map(card => ({...card, target: card.target || ({监测服务: auth.can('system:monitor') ? '/admin/system' : null,预测服务:auth.can('model:view') ? '/admin/models' : null,数据同步:auth.can('data:source') ? '/admin/data-sources' : null}[card.label])})))
function openRecent(item) { router.push({path:'/admin/audit',query:{keyword:item.title.split(' · ')[0]}}) }
const loading = ref(false)
const error = ref('')
const dashboard = ref({
  statusCards: [],
  quickLinks: [],
  recent: {}
})

const recentGroups = computed(() => [
  { title: '模型与参数', items: dashboard.value.recent?.models || [] },
  { title: '风险策略', items: dashboard.value.recent?.risks || [] },
  { title: '同步与工单处理', items: dashboard.value.recent?.data || [] }
])

onMounted(loadDashboard)

async function loadDashboard() {
  loading.value = true
  error.value = ''
  try {
    const res = await getAdminDashboard()
    dashboard.value = res?.data || dashboard.value
    window.dispatchEvent(new CustomEvent('admin-meta-refreshed',{detail:res?.data}))
  } catch (err) {
    error.value = err?.response?.data?.message || err?.message || '无法读取后台数据库，请检查服务后重试'
  } finally {
    loading.value = false
  }
}

function go(target) {
  router.push(target)
}
</script>

<style scoped>
.dashboard-page {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.status-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}

.metric-card,
.panel,
.state-card {
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  box-shadow: 0 8px 20px rgba(15, 23, 42, 0.04);
}

.metric-card {
  min-height: 88px;
  padding: 14px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}

.metric-card span {
  color: #64748b;
  font-size: 12px;
}

.metric-card strong {
  font-size: 19px;
  line-height: 1.25;
}

.panel {
  padding: 16px;
  min-width: 0;
}

.panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
}

.panel-head h2 {
  margin: 0;
  font-size: 16px;
}

.panel-head button,
.state-card button {
  border: 1px solid #bfdbfe;
  color: #1d4ed8;
  background: #eff6ff;
  border-radius: 6px;
  padding: 7px 10px;
  cursor: pointer;
}

.config-list,
.recent-list {
  display: flex;
  flex-direction: column;
  gap: 9px;
}

.config-row,
.recent-item {
  min-width: 0;
  border: 1px solid #e2e8f0;
  background: #f8fafc;
  border-radius: 6px;
}

.config-row div,
.recent-item {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.config-row span,
.recent-item span,
.empty-line {
  color: #64748b;
  font-size: 12px;
}

.config-row {
  width: 100%;
  min-height: 58px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding: 10px 12px;
  cursor: pointer;
  text-align: left;
  color: #0f172a;
}

.config-row em {
  flex: 0 0 auto;
  color: #2563eb;
  font-style: normal;
  font-weight: 700;
}

.recent-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}

.recent-list h3 {
  margin: 0 0 8px;
  font-size: 14px;
}

.recent-item {
  padding: 10px;
}

.state-card {
  padding: 24px;
}

.state-card.error {
  color: #b91c1c;
}

.text-success {
  color: #15803d;
}

.text-warning {
  color: #b45309;
}

.text-danger {
  color: #dc2626;
}

@media (max-width: 1280px) {
  .status-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }

  .recent-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }

}

@media (max-width: 900px) {
  .status-grid,
  .recent-grid {
    grid-template-columns: 1fr;
  }
}
</style>

<style scoped>.metric-card{height:104px;box-sizing:border-box;transition:border-color .15s}.metric-card[tabindex="0"]:hover,.metric-card:focus-visible{border-color:#60a5fa;outline:2px solid #dbeafe}.metric-card span{font-size:14px}.recent-item{text-align:left;color:#1e293b;width:100%;cursor:pointer;min-height:62px}.recent-item:disabled{cursor:default;opacity:1}.empty-line{padding:16px;border:1px dashed #cbd5e1;border-radius:6px}.config-row{min-height:68px}.config-row strong{font-size:14px}.config-row:hover{border-color:#93c5fd}@media(min-width:1800px){.status-grid{grid-template-columns:repeat(6,minmax(0,1fr))}}</style>
