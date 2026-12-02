<template>
  <main class="forbidden-page">
    <section class="forbidden-card">
      <strong>403</strong>
      <h1>无权访问该页面</h1>
      <p>当前账号缺少后台访问权限或页面权限。请联系系统管理员分配角色后重试。</p>
      <div class="actions">
        <button type="button" @click="goHome">返回业务前台</button>
        <button type="button" class="ghost" @click="goLogin">重新登录</button>
      </div>
    </section>
  </main>
</template>

<script setup>
import { useRouter } from 'vue-router'

const router = useRouter()

function goHome() {
  router.push('/')
}

function goLogin() {
  router.push('/login')
}
</script>

<style scoped>
.forbidden-page {
  min-height: 100vh;
  display: grid;
  place-items: center;
  background: #f4f7fb;
  color: #0f172a;
}

.forbidden-card {
  width: min(460px, calc(100vw - 32px));
  padding: 34px;
  border-radius: 8px;
  background: #ffffff;
  border: 1px solid #e2e8f0;
  box-shadow: 0 18px 38px rgba(15, 23, 42, 0.08);
}

.forbidden-card strong {
  display: block;
  color: #dc2626;
  font-size: 54px;
  line-height: 1;
}

.forbidden-card h1 {
  margin: 14px 0 8px;
  font-size: 22px;
}

.forbidden-card p {
  color: #64748b;
  line-height: 1.6;
}

.actions {
  margin-top: 22px;
  display: flex;
  gap: 10px;
}

button {
  height: 38px;
  padding: 0 14px;
  border-radius: 6px;
  border: 1px solid #1d4ed8;
  background: #2563eb;
  color: #ffffff;
  cursor: pointer;
}

button.ghost {
  color: #334155;
  background: #ffffff;
  border-color: #cbd5e1;
}
</style>
