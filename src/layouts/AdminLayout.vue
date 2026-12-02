<template>
  <div class="admin-shell enterprise" :class="{'nav-collapsed':navCollapsed}">
    <aside class="admin-sidebar">
      <div class="brand">
        <div class="brand-symbol"><i class="fa fa-cubes"></i></div><div><strong>{{ BRAND_NAME }}<span class="brand-subtitle">算力预测管理平台</span></strong><span>RESOURCES OPERATIONS</span></div>
      </div>

      <button class="nav-collapse" type="button" :aria-label="navCollapsed?'展开导航':'折叠导航'" @click="navCollapsed=!navCollapsed"><i :class="navCollapsed?'fa fa-angle-double-right':'fa fa-angle-double-left'"></i></button><div class="nav-caption">工作空间 / WORKSPACE</div><nav class="admin-menu">
        <button
          v-for="item in visibleMenus"
          :key="item.path" :title="item.title"
          type="button"
          class="menu-item"
          :class="{ active: route.path === item.path }"
          @click="go(item.path)"
        >
          <i :class="item.icon"></i>
          <span>{{ item.title }}</span>
        </button>
      </nav>
    <div class="sidebar-footer"><span class="workspace-dot"></span><div><strong>算力业务管理</strong><span>统一配置 · 授权访问</span></div></div></aside>

    <section class="admin-main">
      <header class="admin-topbar">
        <div class="status-strip">
          <span>环境：{{ dashboardMeta.environment }}</span>
          <span v-if="route.path.startsWith('/admin')" :title="scopeLabel(authStore.currentUser?.scope)">管理范围：{{ scopeLabel(authStore.currentUser?.scope) }}</span>
          <span>模型：{{ dashboardMeta.modelVersion }}</span>
          <span>参数：{{ dashboardMeta.configVersion }}</span>
          <span :class="['service-dot', serviceClass]">业务服务：{{ dashboardMeta.serviceStatusText }}</span><span v-if="dashboardMeta.aiStatus">千问：{{ dashboardMeta.aiStatus }}</span>
        </div>

        <div class="user-actions">
          <button class="ghost-button" type="button" @click="goBusiness">
            <i class="fa fa-arrow-left"></i>
            返回前台
          </button>
          <div class="admin-user">
            <span>{{ serviceName }}</span>
            <button type="button" @click="toggleUserMenu">
              <i class="fa fa-chevron-down"></i>
            </button>
            <div v-if="userMenuOpen" class="user-menu">
              <RouterLink to="/admin/account">个人中心</RouterLink>
              <button type="button" @click="goBusiness">返回业务前台</button>
              <button type="button" @click="changePassword">修改密码</button>
              <button type="button" class="danger" @click="logout">退出登录</button>
            </div>
          </div>
        </div>
      </header>

      <main class="admin-content">
        <div class="page-heading">
          <div>
            <span class="breadcrumb">工作空间 <span>/</span> 后台管理 <span>/</span> {{ routeTitle }}</span>
            <h1>{{ routeTitle }}</h1><p class="page-description">{{ pageDescription }}</p>
          </div><div id="admin-page-actions" class="page-actions"></div>
        </div>
        <RouterView />
      </main>
    </section>
  </div>
</template>

<script setup>
import { computed, onMounted, onBeforeUnmount, watch, ref } from 'vue'
import { RouterLink, RouterView, useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { scopeLabel } from '@/services/admin'
import { getAdminDashboard } from '@/api/adminDashboard'
import { BRAND_NAME } from '@/config/branding'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const userMenuOpen = ref(false),navCollapsed=ref(false)
const dashboardMeta = ref({
  environment: '开发',
  modelVersion: '待接入',
  configVersion: '待接入',
  serviceStatus: 'UNKNOWN',
  serviceStatusText: '未知'
})

const menus = [
  { title: '管理概览', path: '/admin/dashboard', icon: 'fa fa-chart-line' },
  { title: '预测模型与参数', path: '/admin/models', icon: 'fa fa-sliders' },
  { title: '风险策略', path: '/admin/risk-rules', icon: 'fa fa-shield' },
  { title: '数据源管理', path: '/admin/data-sources', icon: 'fa fa-database' },
  { title: '工单策略', path: '/admin/workorder-rules', icon: 'fa fa-tasks' },
  { title: '角色权限', path: '/admin/roles', icon: 'fa fa-user-shield' },
  { title: '审计日志', path: '/admin/audit', icon: 'fa fa-clipboard-list' },
  { title: '系统监控', path: '/admin/system', icon: 'fa fa-heartbeat' },
  { title: '个人中心', path: '/admin/account', icon: 'fa fa-user' }
]

const menuPermissions=['admin:dashboard','model:view','risk:view','data:source','workorder-rule:view','role:view','audit:view','system:monitor','account:view']
const visibleMenus=computed(()=>menus.filter((_,i)=>authStore.can(menuPermissions[i])))
const pageDescription = computed(() => ({'/admin/dashboard':'掌握服务与业务运行概况，从关键事项进入日常管理。','/admin/models':'管理预测模型与参数版本，追踪评估结果和业务配置。','/admin/risk-rules':'统一三节点负载偏斜度判定口径，配置分级阈值与处置策略。','/admin/data-sources':'管理数据连接与同步配置，持续关注数据质量和来源。','/admin/workorder-rules':'统一任务生成条件、处理时限与审核反馈要求。','/admin/roles':'管理角色职责、功能权限及数据访问范围。','/admin/audit':'追踪重要配置和业务操作，核查变更内容与执行结果。','/admin/system':'查看关键服务健康状态，检查异常与服务可用性。','/admin/account':'维护个人资料、账号安全及当前授权信息。'}[route.path] || '在授权范围内管理平台配置与业务记录。'))
const routeTitle = computed(() => route.meta?.title || '后台管理')
const serviceName = computed(() => authStore.currentUser?.name || authStore.currentUser?.username || localStorage.getItem('username') || '管理员')
const serviceClass = computed(() => `status-${dashboardMeta.value.serviceStatus.toLowerCase()}`)

async function refreshMeta() {
 try{
  if(!authStore.can('admin:dashboard'))return
  const res = await getAdminDashboard()
  const data = res?.data
  if (!data) return
  updateMeta(data)
 }catch{dashboardMeta.value.serviceStatus='UNKNOWN';dashboardMeta.value.serviceStatusText='连接失败'}
}
function updateMeta(data){if(!data)return
  dashboardMeta.value = {
    environment: data.environment || '开发',
    modelVersion: (data.currentModel?.name||'')+' v'+(data.currentModel?.version||'待接入'),
    configVersion: data.currentConfig?.version || '待接入',
    serviceStatus: data.serviceStatus || 'UNKNOWN',
    serviceStatusText: statusText(data.serviceStatus),
    aiStatus: data.aiService?.status
  }
}
function metaEvent(event){updateMeta(event.detail)}
watch(()=>route.fullPath,refreshMeta)
onMounted(()=>{refreshMeta();window.addEventListener('admin-data-updated',refreshMeta);window.addEventListener('admin-meta-refreshed',metaEvent)})
onBeforeUnmount(()=>{window.removeEventListener('admin-data-updated',refreshMeta);window.removeEventListener('admin-meta-refreshed',metaEvent)})

function statusText(status) {
  const map = {
    NORMAL: '正常',
    WARNING: '告警',
    ERROR: '异常',
    UNKNOWN: '未知'
  }
  return map[status] || '未知'
}

function toggleUserMenu() {
  userMenuOpen.value = !userMenuOpen.value
}

function goBusiness() {
  router.push('/')
}

function go(path) {
  router.push(path)
}

function changePassword() {
  userMenuOpen.value = false
  router.push('/admin/account')
}

async function logout() {
  await authStore.logout()
  router.push('/login')
}
</script>

<style src="@/styles/admin-enterprise.css"></style>
