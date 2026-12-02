<template><section class="account-page enterprise-account"><div v-if="loading" class="panel">加载个人中心...</div><div v-else-if="error" class="panel error" role="alert">{{ error }}</div><template v-else>
<section class="profile-card"><div class="avatar">{{ account.profile.avatarText }}</div><div class="profile-main"><span class="section-eyebrow">MY ACCOUNT</span><h2>{{ account.profile.name }}</h2><p>{{ account.profile.username }} · {{ account.profile.organization }}</p><div class="tag-row"><span v-for="role in account.profile.roles" :key="role">{{ role }}</span><span class="status-tag success">{{ account.profile.status }}</span></div></div><div class="profile-meta"><span>创建时间 · {{ account.profile.createdAt }}</span><span>最近登录 · {{ account.profile.lastLoginAt }}</span><span>授权范围 · {{ scopeText }}</span></div></section>
<nav class="account-tabs" aria-label="账个服务设置分区"><button v-for="item in [{key:'profile',title:'个人资料'},{key:'security',title:'账号安全'},{key:'permissions',title:'我的权限与范围'},{key:'logs',title:'我的操作日志'}]" :key="item.key" :class="{active:tab===item.key}" :aria-current="tab===item.key?'page':undefined" @click="tab=item.key">{{ item.title }}</button></nav>
<div v-if="tab==='profile'" class="account-settings-grid"><section class="panel"><div class="section-head"><div><span class="section-eyebrow">PERSONAL INFORMATION</span><h3>个人资料</h3><p>维护显示名称与联系信息。</p></div></div><form class="account-form" @submit.prevent="saveProfile"><label>姓名 / 显示名称<input v-model.trim="profileForm.name" aria-label="姓名" required></label><label>手机<input v-model.trim="profileForm.phone" aria-label="手机" placeholder="填写手机号码" inputmode="tel"></label><label>邮箱<input v-model.trim="profileForm.email" aria-label="邮箱" placeholder="填写电子邮箱" type="email"></label><p v-if="profileMessage" role="status" class="notice">{{ profileMessage }}</p><div class="dialog-actions"><button>保存资料</button></div></form></section><aside class="panel scope-summary"><span class="section-eyebrow">ACCESS CONTEXT</span><h3>数据访问范围</h3><strong>{{ scopeText }}</strong><p>账号所属区域：{{ account.profile.region }}</p><p>此处展示现有授权上限。实际访问仍受角色功能权限和角色数据范围约束，由后端验证。</p><div class="section-actions"><button v-if="auth.isAdmin" @click="router.push('/admin/dashboard')">进入管理后台</button><button class="ghost" @click="router.push('/')">返回前台</button></div></aside></div>
<section v-if="tab==='security'" class="panel"><div class="section-head"><div><span class="section-eyebrow">ACCOUNT SECURITY</span><h3>账号安全</h3><p>修改密码后，所有会话（包括当前会话）将退出。</p></div></div><div class="security-grid"><div><span>绑定手机</span><strong>{{ account.security.phone||'未填写' }}</strong></div><div><span>绑定邮箱</span><strong>{{ account.security.email||'未填写' }}</strong></div><div><span>登录设备</span><strong>{{ account.security.activeDevices }}</strong></div><div><span>密码更新</span><strong>{{ account.security.lastPasswordChangeAt }}</strong></div></div><form class="password-form account-form" @submit.prevent="changePassword"><label>旧密码<input v-model="passwordForm.oldPassword" type="password" autocomplete="current-password" aria-label="旧密码" placeholder="请输入旧密码"></label><label>新密码<input v-model="passwordForm.newPassword" type="password" autocomplete="new-password" aria-label="新密码" placeholder="至少 8 位"></label><label>确认新密码<input v-model="passwordForm.confirmPassword" type="password" autocomplete="new-password" aria-label="确认新密码" placeholder="再次输入新密码"></label><label class="checkbox-line"><input type="checkbox" checked disabled>修改成功后退出全部会话（含当前会话）</label><p v-if="passwordMessage" :class="passwordMessageType" role="alert">{{ passwordMessage }}</p><div class="dialog-actions"><button type="submit">提交修改</button></div></form></section>
<template v-if="tab==='permissions'"><section class="panel scope-summary"><span class="section-eyebrow">DATA ACCESS</span><h3>数据访问范围</h3><strong>{{ scopeText }}</strong><p>服务授权与角色授权取交集；角色配置请由具备权限的管理员在角色权限页完成。</p></section><section class="panel"><div class="section-head"><div><h3>我的功能权限</h3><p>按真实授权编码分组；悬浮可查看对应编码。</p></div><span class="muted">{{ account.profile.permissions?.length||0 }} 项授权</span></div><div class="account-permissions"><section v-for="g in permissionSections" :key="g.name"><h4>{{ g.name }}</h4><ul><li v-for="permission in g.permissions" :key="permission" :title="permission"><span>{{ permissionAction(permission) }}</span><small>已授权</small></li></ul></section><p v-if="!permissionSections.length" class="empty-line">暂无功能授权</p></div></section></template>
<section v-if="tab==='logs'" class="panel"><div class="section-head"><div><span class="section-eyebrow">MY ACTIVITY</span><h3>我的操作日志</h3><p>仅展示当前接口返回的开发服务操作记录。</p></div></div><div class="filters"><label>关键字<input v-model="filters.keyword" aria-label="开发服务日志关键字" placeholder="模块 / 操作" @input="logPage=1"></label><label>执行结果<select v-model="filters.status" aria-label="开发服务日志状态" @change="logPage=1"><option value="">全部状态</option><option>成功</option><option>失败</option></select></label><button class="ghost" @click="filters.keyword='';filters.status='';logPage=1">重置</button></div><div class="account-table"><table><thead><tr><th>操作时间</th><th>模块</th><th>操作</th><th>结果</th></tr></thead><tbody><tr v-for="log in pagedLogs" :key="log.time+log.action"><td>{{ log.time }}</td><td>{{ log.module }}</td><td>{{ log.action }}</td><td><span :class="['status-tag',log.status==='成功'?'success':'danger']">{{ log.status }}</span></td></tr><tr v-if="!filteredLogs.length"><td colspan="4" class="empty-line">暂无符合条件的开发服务记录</td></tr></tbody></table></div><footer class="admin-pagination"><span>共 {{ filteredLogs.length }} 条</span><button class="ghost" :disabled="logPage<=1" @click="logPage--">上一页</button><span>{{ Math.min(logPage,logPages) }} / {{ logPages }}</span><button class="ghost" :disabled="logPage>=logPages" @click="logPage++">下一页</button></footer></section>
</template></section></template>
<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import {permissionGroups,permissionAction} from '@/components/admin/permissionLabels'
import request from '@/api/request'
import {useRouter} from 'vue-router'
import {useAuthStore} from '@/stores/auth'
import { getAdminAccount } from '@/api/adminAccount'

const tab=ref('profile'),logPage=ref(1);const permissionSections=computed(()=>permissionGroups(account.value.profile.permissions||[])),logPages=computed(()=>Math.max(1,Math.ceil(filteredLogs.value.length/5))),pagedLogs=computed(()=>filteredLogs.value.slice((Math.min(logPage.value,logPages.value)-1)*5,Math.min(logPage.value,logPages.value)*5));
const router=useRouter(),auth=useAuthStore(),profileForm=reactive({name:'',phone:'',email:''}),profileMessage=ref('')
const scopeText=computed(()=>{const s=account.value.profile.scope||{};return ({ALL:'全部数据',REGIONS:'指定区域',CLUSTERS:'指定集群',SELF:'仅本人或本人负责工单'}[s.type]||'未授权')+' '+[...(s.regionIds||[]),...(s.clusterIds||[])].join('、')})
const loading = ref(false)
const error = ref('')
const passwordMessage = ref('')
const passwordMessageType = ref('info')
const filters = reactive({ keyword: '', status: '' })
const passwordForm = reactive({
  oldPassword: '',
  newPassword: '',
  confirmPassword: '',
  logoutOthers: true
})
const account = ref({
  profile: {},
  security: {},
  permissionGroups: [],
  auditLogs: []
})

const filteredLogs = computed(() => {
  const keyword = filters.keyword.trim()
  return account.value.auditLogs.filter(log => {
    const keywordMatched = !keyword || log.module.includes(keyword) || log.action.includes(keyword)
    const statusMatched = !filters.status || log.status === filters.status
    return keywordMatched && statusMatched
  })
})

onMounted(loadAccount)

async function loadAccount() {
  loading.value = true
  error.value = ''
  try {
    const res = await getAdminAccount()
    account.value = res?.data || account.value;Object.assign(profileForm,{name:account.value.profile.name,phone:account.value.profile.phone,email:account.value.profile.email})
  } catch (err) {
    error.value = err?.response?.data?.message || err?.message || '个人中心加载失败'
  } finally {
    loading.value = false
  }
}

async function changePassword() {
  passwordMessage.value = ''
  if (!passwordForm.oldPassword) {
    passwordMessageType.value = 'error'
    passwordMessage.value = '请输入旧密码'
    return
  }
  if (passwordForm.newPassword.length < 8) {
    passwordMessageType.value = 'error'
    passwordMessage.value = '新密码至少 8 位'
    return
  }
  if (passwordForm.newPassword !== passwordForm.confirmPassword) {
    passwordMessageType.value = 'error'
    passwordMessage.value = '两次输入的新密码不一致'
    return
  }
  try{await request.post('/api/auth/password',{oldPassword:passwordForm.oldPassword,newPassword:passwordForm.newPassword});auth.clearSession();await router.push('/login')}catch(e){passwordMessageType.value='error';passwordMessage.value=e.message}
}
async function saveProfile(){profileMessage.value='';try{const r=await request.post('/api/auth/profile',{...profileForm});auth.currentUser=r.data;localStorage.setItem('serviceName',r.data.name);window.dispatchEvent(new Event('storage'));await loadAccount();profileMessage.value='个人资料已保存'}catch(e){profileMessage.value=e.message}}
</script>
