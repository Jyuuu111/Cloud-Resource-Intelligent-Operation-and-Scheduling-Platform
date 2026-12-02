import {refresh} from '@/services/platform'
import { createRouter, createWebHashHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import AdminLayout from '@/layouts/AdminLayout.vue'
import AdminDashboard from '@/views/admin/AdminDashboard.vue'
import AdminAccount from '@/views/admin/AdminAccount.vue'
import AdminModelParameters from '@/views/admin/AdminModelParameters.vue'
import AdminPlaceholder from '@/views/admin/AdminPlaceholder.vue'
import AdminProfile from '@/views/AdminProfile.vue'
import Forbidden from '@/views/error/Forbidden.vue'
import Login from '@/views/Auth/Login.vue'
import Register from '@/views/Auth/Register.vue'
import Dashboard from '@/views/Dashboard.vue'
import BaseLib from '@/views/BaseLib.vue'
import Balance from '@/views/Balance.vue'
import DynamicService from '@/views/DynamicService.vue'
import ServiceProfile from '@/views/ServiceProfile.vue'
import WorkOrder from '@/views/WorkOrder.vue'

const ONE_HOUR = 3600 * 1000

const routes = [
  { path: '/login', name: 'Login', component: Login },
  { path: '/register', name: 'Register', component: Register },
  {
    path: '/',
    name: 'Dashboard',
    component: Dashboard,
    meta: { requiresAuth: true }
  },
  { path: '/baselib', name: 'BaseLib', component: BaseLib, meta: { requiresAuth: true } },
  { path: '/balance', name: 'Balance', component: Balance, meta: { requiresAuth: true } },
  { path: '/dynamic', name: 'dynamic', component: DynamicService, meta: { requiresAuth: true } },
  { path: '/profile', name: 'profile', component: ServiceProfile, meta: { requiresAuth: true } },
  { path: '/account', name: 'account', component: AdminProfile, meta: { requiresAuth: true } },
  { path: '/workorder', name: 'workorder', component: WorkOrder, meta: { requiresAuth: true } },
  {
    path: '/admin',
    component: AdminLayout,
    redirect: '/admin/dashboard',
    meta: { requiresAuth: true, admin: true },
    children: [
      {
        path: 'dashboard',
        name: 'AdminDashboard',
        component: AdminDashboard,
        meta: { requiresAuth: true, admin: true, permission: 'admin:dashboard', title: '管理概览' }
      },
      {
        path: 'account',
        name: 'AdminAccount',
        component: AdminAccount,
        meta: { requiresAuth: true, admin: true, permission: 'account:view', title: '个人中心' }
      },
      {
        path: 'models',
        name: 'AdminModels',
        component: AdminModelParameters,
        meta: { requiresAuth: true, admin: true, permission: 'model:view', title: '预测模型与参数', pageKey: 'models' }
      },
      {
        path: 'risk-rules',
        name: 'AdminRiskRules',
        component: AdminPlaceholder,
        meta: { requiresAuth: true, admin: true, permission: 'risk:view', title: '风险策略', pageKey: 'riskRules' }
      },
      {
        path: 'data-sources',
        name: 'AdminDataSources',
        component: AdminPlaceholder,
        meta: { requiresAuth: true, admin: true, permission: 'data:source', title: '数据源管理', pageKey: 'dataSources' }
      },
      {
        path: 'workorder-rules',
        name: 'AdminWorkorderRules',
        component: AdminPlaceholder,
        meta: { requiresAuth: true, admin: true, permission: 'workorder-rule:view', title: '工单策略', pageKey: 'workorderRules' }
      },
      {
        path: 'roles',
        name: 'AdminRoles',
        component: AdminPlaceholder,
        meta: { requiresAuth: true, admin: true, permission: 'role:view', title: '角色权限', pageKey: 'roles' }
      },
      {
        path: 'audit',
        name: 'AdminAudit',
        component: AdminPlaceholder,
        meta: { requiresAuth: true, admin: true, permission: 'audit:view', title: '审计日志', pageKey: 'audit' }
      },
      {
        path: 'system',
        name: 'AdminSystem',
        component: AdminPlaceholder,
        meta: { requiresAuth: true, admin: true, permission: 'system:monitor', title: '系统监控', pageKey: 'system' }
      }
    ]
  },
  { path: '/403', name: 'Forbidden', component: Forbidden }
]

const router = createRouter({
  history: createWebHashHistory(),
  routes
})

function clearLogin() {
  localStorage.removeItem('isLoggedIn')
  localStorage.removeItem('loginTime')
}

function isLocalLoginValid() {
  const isLoggedIn = localStorage.getItem('isLoggedIn')
  const loginTime = localStorage.getItem('loginTime')

  if (!isLoggedIn) return false
  if (loginTime && Date.now() - Number(loginTime) > ONE_HOUR) {
    clearLogin()
    return false
  }
  return true
}

router.beforeEach(async (to) => {
  const requiresAuth = to.matched.some(record => record.meta.requiresAuth)
  if (!requiresAuth) return true

  if (!isLocalLoginValid()) {
    return to.path.startsWith('/admin')
      ? { path: '/login', query: { redirect: to.fullPath } }
      : '/login'
  }

  const authStore=useAuthStore()
  const current=await authStore.ensureCurrentUser(true)
  if(!current)return {path:'/login',query:{redirect:to.fullPath}}
  const requiresAdmin=to.matched.some(record=>record.meta.admin)
  if(requiresAdmin&&!authStore.can('admin:access'))return '/403'
  if(to.meta.permission&&!authStore.can(to.meta.permission))return '/403'
  const businessPermissions={'/':'business:view','/baselib':'data:view','/balance':'risk:view','/dynamic':'dynamic:view','/profile':'profile:view','/workorder':'workorder:view'}
  if(businessPermissions[to.path]&&!authStore.can(businessPermissions[to.path]))return '/403'

  return true
})

const viewForRoute={'/':'dashboard','/baselib':'baselib','/balance':'balance','/dynamic':'dynamic','/profile':'profile','/workorder':'workorder'}
router.beforeResolve(async to=>{const view=viewForRoute[to.path];if(view){try{await refresh(view,{page:1,limit:10,filters:{},activate:true})}catch(e){console.error(e.message)}}})

export default router
