<template>
  <main class="login-page">
    <div class="login-atmosphere" aria-hidden="true">
      <div class="ambient-grid"></div>
      <div class="ambient-orbit orbit-one"></div>
      <div class="ambient-orbit orbit-two"></div>
      <span v-for="index in 3" :key="`trail-${index}`" class="ambient-trail" :style="{ '--trail': index }"></span>
      <span v-for="index in 20" :key="`particle-${index}`" class="resource-particle" :style="particleStyle(index)"></span>
      <div class="resource-scene">
        <div class="scene-halo"></div>
        <img class="resource-illustration" src="@/assets/login-cloud-scene.svg" alt="" fetchpriority="high" decoding="async">
        <svg class="resource-network" viewBox="0 0 2172 724" fill="none">
          <path class="resource-route" d="M240 525 548 350 713 445 881 330 1060 445 1308 294" />
          <path class="resource-route route-secondary" d="M1315 565 1515 444 1680 547 1850 443 2060 391" />
          <g v-for="(node, index) in resourceNodes" :key="index" :style="{ '--node-delay': `${index * -1.1}s` }">
            <circle class="node-ripple" :cx="node[0]" :cy="node[1]" r="11" />
            <circle class="node-light" :cx="node[0]" :cy="node[1]" r="3.5" />
          </g>
        </svg>
      </div>
    </div>

    <header class="login-topbar">
      <a class="brand" href="#/login" aria-label="CloudScope登录首页">
        <span class="brand-mark" aria-hidden="true">
          <svg viewBox="0 0 32 32" fill="none"><path d="M18.5 3 7 18h8l-1.5 11L25 13h-8L18.5 3Z" fill="currentColor" /></svg>
        </span>
        <span class="brand-copy"><strong>{{ BRAND_NAME }}</strong><span>CLOUD RESOURCE OPERATIONS</span></span>
      </a>
      <div class="topbar-caption"><span></span>云资源智能运维平台</div>
    </header>

    <div class="login-main">
      <section class="resource-section" aria-labelledby="platform-title">
        <div class="hero-copy">
          <p class="eyebrow"><span></span> CONNECTING RESOURCES · EMPOWERING INSIGHT</p>
          <h1 id="platform-title">云资源智能运维平台</h1>
          <p class="hero-tagline">感知算力脉动<span>，</span><br class="mobile-break">让管理更有预见</p>
          <p class="hero-description">从数据感知到智能研判，连接集群运行的每一个环节。<br>让风险及时可见，让决策有据可依。</p>
        </div>
        <div class="feature-strip" aria-label="平台核心能力">
          <div class="feature-item"><span class="feature-number">01</span><div><h2>全域感知</h2><p>多源数据融合 · 运行全景可视</p></div></div>
          <div class="feature-item"><span class="feature-number">02</span><div><h2>智能研判</h2><p>负载偏斜分析 · 资源负载趋势预测</p></div></div>
          <div class="feature-item"><span class="feature-number">03</span><div><h2>业务协同</h2><p>服务精准画像 · 工单闭环管理</p></div></div>
        </div>
      </section>

      <section class="login-section" aria-labelledby="login-title">
        <div class="login-card">
          <div class="card-topline" aria-hidden="true"></div>
          <div class="card-eyebrow"><span class="card-symbol" aria-hidden="true">✦</span> CloudScope · 工作空间 <span class="card-index">/ 01</span></div>
          <div class="login-heading"><p class="welcome-en">WELCOME BACK</p><h2 id="login-title">欢迎登录</h2><p>登录您的账号，开启集群智慧管理</p></div>

          <form class="login-form" @submit.prevent="handleLogin" :aria-busy="loginBusy">
            <div class="form-group">
              <label for="login-username">账号 <span>ACCOUNT</span></label>
              <div class="input-wrapper">
                <svg class="field-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><circle cx="12" cy="8" r="3.5"/><path d="M5 21v-3a7 7 0 0 1 14 0v3"/></svg>
                <input id="login-username" v-model.trim="username" type="text" placeholder="请输入服务名" autocomplete="username" required :disabled="loginBusy">
              </div>
            </div>
            <div class="form-group">
              <label for="login-password">登录密码 <span>PASSWORD</span></label>
              <div class="input-wrapper">
                <svg class="field-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><rect x="5" y="10" width="14" height="11" rx="2"/><path d="M8 10V6a4 4 0 0 1 8 0v4M12 14v3"/></svg>
                <input id="login-password" v-model="password" :type="showPassword ? 'text' : 'password'" placeholder="请输入密码" autocomplete="current-password" required :disabled="loginBusy">
                <button class="password-toggle" type="button" :aria-label="showPassword ? '隐藏密码' : '显示密码'" :aria-pressed="showPassword" @click="showPassword = !showPassword" :disabled="loginBusy">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/><path v-if="showPassword" d="m3 3 18 18"/></svg>
                </button>
              </div>
            </div>
            <div class="session-note"><svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.4" aria-hidden="true"><path d="m10 2 6 2.5v5c0 4-6 7.5-6 7.5S4 13.5 4 9.5v-5L10 2Z"/><path d="m7 9 2 2 4-4"/></svg>账号权限关联，业务协同有序</div>
            <p v-if="loginError" class="login-error" role="alert">{{ loginError }}</p>
            <button class="login-submit" type="submit" :disabled="loginBusy"><span v-if="loginBusy" class="loading-spinner" aria-hidden="true"></span><span>{{ loginBusy ? '正在登录…' : '登 录 平 台' }}</span><svg v-if="!loginBusy" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M4 12h16m-6-6 6 6-6 6"/></svg></button>
            <div class="register-entry"><span>还没有账号？</span><button type="button" @click="goRegister" :disabled="loginBusy">立即注册 <span aria-hidden="true">↗</span></button></div>
          </form>
          <div class="card-footer"><span class="small-diamond" aria-hidden="true"></span>数据驱动决策 · 智慧守护资源使用</div>
        </div>
        <p class="login-aside-note">一站连接数据、分析与业务</p>
      </section>
    </div>

    <footer class="login-footer"><span>© {{ new Date().getFullYear() }} {{ BRAND_NAME }} <span class="footer-divider">/</span> 云资源智能运维平台</span><span class="footer-motto">以数据洞察运行 · 以智能连接未来</span></footer>
  </main>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import request from '@/api/request'
import { useAuthStore } from '@/stores/auth'
import { BRAND_NAME } from '@/config/branding'

const username = ref('')
const password = ref('')
const showPassword = ref(false)
const router = useRouter()
const route = useRoute()
const auth = useAuthStore()
const loginBusy = ref(false)
const loginError = ref('')
const resourceNodes = [[240, 525], [548, 350], [713, 445], [881, 330], [1060, 445], [1308, 294], [1515, 444], [1850, 443]]
const particleStyle = index => ({
  '--particle-x': `${(index * 37) % 100}%`,
  '--particle-delay': `${index * -1.7}s`,
  '--particle-duration': `${13 + (index % 5) * 3}s`,
  '--particle-size': `${index % 3 === 0 ? 3 : 2}px`
})

const handleLogin = async () => {
  if (loginBusy.value) return
  loginBusy.value = true
  loginError.value = ''
  try {
    const res = await request.post('/api/auth/login', { username: username.value, password: password.value })
    localStorage.removeItem('token')
    localStorage.setItem('isLoggedIn', 'true')
    localStorage.setItem('loginTime', String(Date.now()))
    localStorage.setItem('username', res.data.username)
    localStorage.setItem('serviceName', res.data.name)
    auth.currentUser = res.data
    auth.loaded = true
    const redirect = route.query.redirect
    const target = typeof redirect === 'string' && redirect.startsWith('/') && !redirect.startsWith('//')
      ? redirect
      : res.data.permissions.includes('business:view') ? '/' : '/account'
    await router.push(target)
  } catch (error) {
    loginError.value = error.message
  } finally {
    loginBusy.value = false
  }
}
const goRegister = () => router.push('/register')
</script>

<style scoped>
.login-page {
  --login-text: #edf6ff;
  --login-muted: #8fa6c1;
  --login-cyan: #55d9f6;
  position: relative;
  isolation: isolate;
  width: 100%;
  height: 100vh;
  height: 100dvh;
  min-height: 600px;
  overflow-x: hidden;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  color: var(--login-text);
  font-family: 'Microsoft YaHei', 'PingFang SC', sans-serif;
  background: radial-gradient(ellipse at 28% 53%, #10376570 0, transparent 51%), radial-gradient(ellipse at 91% 25%, #16385460 0, transparent 39%), #070f20;
}
.login-page *, .login-page *::before, .login-page *::after { box-sizing: border-box; }
.login-atmosphere { position: absolute; inset: 0; overflow: hidden; z-index: -1; pointer-events: none; }
.ambient-grid { position: absolute; inset: 0; z-index: -1; pointer-events: none; background-image: radial-gradient(#5ea5d840 .7px, transparent .7px); background-size: 25px 25px; mask-image: linear-gradient(90deg, #0009, #0002 65%, transparent); }
.ambient-orbit { position: absolute; z-index: -1; border: 1px solid #5d9bc70a; border-radius: 50%; pointer-events: none; width: 1000px; height: 1000px; }
.orbit-one { left: -390px; top: -400px; }
.orbit-two { right: -750px; bottom: -700px; width: 1400px; height: 1400px; }
.login-topbar, .login-footer { position: relative; width: 100%; display: flex; align-items: center; justify-content: space-between; flex-shrink: 0; }
.login-topbar { padding: 32px 4.2%; }
.brand { display: flex; align-items: center; gap: 13px; text-decoration: none; color: inherit; }
.brand-mark { display: grid; place-items: center; width: 44px; height: 48px; color: #8ae8ff; border: 1px solid #51c8f04d; border-radius: 12px 3px 12px 3px; background: linear-gradient(145deg, #48bfff26, #1b559419); box-shadow: inset 0 0 16px #30b8e110; }
.brand-mark svg { width: 27px; height: 27px; }
.brand-copy { display: flex; flex-direction: column; gap: 6px; }
.brand-copy strong { font-size: 23px; letter-spacing: 5px; font-weight: 600; }
.brand-copy > span { color: #718aa6; font-size: 9px; letter-spacing: 1.7px; }
.topbar-caption { color: #99adc4; font-size: 12px; display: flex; align-items: center; gap: 10px; letter-spacing: 2px; }
.topbar-caption > span { width: 5px; height: 5px; background: #51c9e6; box-shadow: 0 0 9px #41caff60; transform: rotate(45deg); }
.login-main { position: relative; flex: 1; width: 100%; max-width: 1680px; margin: 0 auto; padding: 22px 5.3% 40px; display: grid; grid-template-columns: minmax(0, 1fr) minmax(340px, 402px); align-items: center; gap: clamp(35px, 5vw, 100px); }
.resource-section { min-width: 0; }
.eyebrow { display: flex; align-items: center; gap: 10px; font-size: 10px; letter-spacing: 2.6px; color: #74bad6; margin: 0 0 20px; }
.eyebrow > span { display: block; width: 25px; height: 1px; background: #4bcfee; }
h1 { font-size: clamp(29px, 3.1vw, 49px); font-weight: 600; letter-spacing: 4px; line-height: 1.3; margin: 0; }
.hero-tagline { font-size: clamp(21px, 2vw, 31px); font-weight: 300; margin: 14px 0 20px; letter-spacing: 2px; color: #83d8f2; }
.hero-tagline > span { color: #48708c; }
.mobile-break { display: none; }
.hero-description { font-size: 13px; color: #8da6c2; line-height: 1.95; letter-spacing: .7px; }
.resource-scene { position: absolute; width: 112%; left: -6%; bottom: -2.8vw; pointer-events: none; }
.scene-halo { position: absolute; inset: 6% 0 0; background: radial-gradient(ellipse, #0486d83b, transparent 70%); animation: halo-breathe 7s ease-in-out infinite; }
.resource-illustration { display: block; position: relative; width: 100%; height: auto; margin: 0; opacity: .68; filter: drop-shadow(0 8px 24px #008dff30); mask-image: linear-gradient(180deg, transparent, #000 18%); animation: scene-breathe 8s ease-in-out infinite; }
.resource-network { position: absolute; inset: 0; width: 100%; height: 100%; opacity: .72; }
.resource-route { stroke: #9ceeff; stroke-width: 2; stroke-linecap: round; stroke-dasharray: 18 280; animation: resource-transmit 14s linear infinite; filter: drop-shadow(0 0 5px #4edaff); }
.route-secondary { animation-duration: 19s; animation-delay: -8s; opacity: .65; }
.node-ripple { stroke: #5cdaff; stroke-width: 1.4; transform-artifactState: fill-box; transform-origin: center; animation: node-expand 4.5s ease-out infinite; animation-delay: var(--node-delay); }
.node-light { fill: #c4f4ff; filter: drop-shadow(0 0 7px #45d4ff); animation: node-breathe 4.5s ease-in-out infinite; animation-delay: var(--node-delay); }
.resource-particle { position: absolute; left: var(--particle-x); bottom: -10px; width: var(--particle-size); height: var(--particle-size); border-radius: 50%; background: #92e6ff; box-shadow: 0 0 8px #4dccffb3; opacity: 0; animation: particle-rise var(--particle-duration) linear infinite; animation-delay: var(--particle-delay); }
.ambient-trail { position: absolute; left: -25%; top: calc(15% + var(--trail) * 16%); width: 170px; height: 1px; background: linear-gradient(90deg, transparent, #67d8ffb3, transparent); box-shadow: 0 0 8px #36bfff44; opacity: 0; animation: ambient-transmit 18s linear infinite; animation-delay: calc(var(--trail) * -6s); }
.brand-mark { animation: brand-breathe 6s ease-in-out infinite; }
.card-topline { overflow: hidden; }
.card-topline::after { content: ''; position: absolute; inset: 0; width: 30%; background: linear-gradient(90deg, transparent, #c0f4ff, transparent); animation: card-signal 7s ease-in-out infinite; }
.feature-strip { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin-top: 28px; border-top: 1px solid #5e9ac026; padding-top: 22px; }
.feature-item { display: flex; gap: 11px; align-items: flex-start; }
.feature-item + .feature-item { border-left: 1px solid #5e9ac021; padding-left: 15px; }
.feature-number { color: #4985a7; font-size: 11px; letter-spacing: 1px; padding-top: 3px; font-family: monospace; }
.feature-item h2 { font-size: 14px; font-weight: 500; letter-spacing: 2px; margin: 0 0 8px; color: #c1e1f3; }
.feature-item p { font-size: 10px; color: #708ca8; line-height: 1.6; margin: 0; white-space: nowrap; }
.login-section { min-width: 0; position: relative; padding: 14px 0; }
.login-section::before { content: ''; position: absolute; inset: 12% 0; background: radial-gradient(ellipse, #1472b61c, transparent 70%); z-index: -1; }
.login-card { position: relative; padding: 27px 34px 0; border: 1px solid #638dbb35; background: linear-gradient(145deg, #192f4ae6, #101e34f5 50%, #101d30f5); border-radius: 18px; box-shadow: 0 26px 80px #00000040, inset 0 1px 0 #a8dcff09; backdrop-filter: blur(20px); }
.card-topline { position: absolute; height: 1px; top: -1px; left: 32px; right: 32px; background: linear-gradient(90deg, transparent, #6bd8edaa, transparent); }
.card-eyebrow { color: #91b1cb; font-size: 11px; display: flex; align-items: center; letter-spacing: 1px; gap: 7px; }
.card-symbol { color: #66cee9; font-size: 17px; }
.card-index { margin-left: auto; color: #59758f; font: 10px monospace; }
.login-heading { margin: 36px 0 29px; }
.welcome-en { font-size: 9px; color: #5db0cf; letter-spacing: 2.5px; margin-bottom: 9px; }
.login-heading h2 { color: #f0f7ff; font-size: 29px; font-weight: 500; letter-spacing: 3px; margin: 0 0 11px; }
.login-heading > p:last-child { color: var(--login-muted); font-size: 12px; letter-spacing: .3px; }
.login-form { display: flex; flex-direction: column; gap: 22px; }
.form-group { display: flex; flex-direction: column; gap: 10px; }
.form-group label { display: flex; align-items: center; justify-content: space-between; font-size: 12px; color: #c6d9e9; letter-spacing: 1px; }
.form-group label span { font-size: 8px; letter-spacing: 1.5px; color: #69839d; }
.input-wrapper { display: flex; align-items: center; position: relative; border: 1px solid #52769a55; border-radius: 7px; background: #09182b80; transition: border-color .2s, box-shadow .2s; }
.input-wrapper:focus-within { border-color: #4eb9e8; box-shadow: 0 0 0 3px #4eb9e810; }
.field-icon { position: absolute; left: 15px; width: 17px; height: 17px; color: #6f91ac; pointer-events: none; }
.input-wrapper input { width: 100%; min-width: 0; height: 48px; padding: 0 43px; border: 0; border-radius: inherit; background: transparent; color: #eff7ff; font: inherit; font-size: 13px; outline: none; box-shadow: none; }
.input-wrapper input::placeholder { color: #68809a; font-size: 12px; }
.input-wrapper input:autofill { box-shadow: inset 0 0 0 1000px #10243a; -webkit-text-fill-color: #eff7ff; caret-color: #eff7ff; }
.password-toggle { position: absolute; right: 3px; top: 3px; display: grid; place-items: center; width: 40px; height: 40px; border: 0; border-radius: 4px; color: #7697b2; background: transparent; cursor: pointer; }
.password-toggle svg { width: 17px; height: 17px; }
.password-toggle:hover { color: #85d9f1; background: #3badd010; }
.session-note { display: flex; gap: 7px; align-items: center; color: #7d99b3; font-size: 10px; margin-top: -6px; }
.session-note svg { color: #5ab3c9; width: 14px; height: 14px; }
.login-submit { display: flex; align-items: center; justify-content: center; gap: 12px; min-height: 48px; border: 1px solid #6cd9f060; border-radius: 7px; background: linear-gradient(105deg, #207edb, #22b6d5); color: white; font: inherit; font-size: 14px; font-weight: 600; cursor: pointer; box-shadow: 0 6px 24px #0c8ecf24, inset 0 1px 0 #b1ebff20; transition: box-shadow .2s, transform .2s; }
.login-submit svg { width: 19px; height: 19px; }
.login-submit:hover:not(:disabled) { transform: translateY(-2px); box-shadow: 0 9px 28px #0d9ada40; }
.login-page button:focus-visible, .brand:focus-visible { outline: 2px solid #85e5ff; outline-offset: 4px; }
.login-page button:disabled { opacity: .65; cursor: wait; }
.login-error { font-size: 12px; color: #ffb5ba; padding: 10px 12px; border: 1px solid #f4828c40; border-radius: 5px; background: #c2455512; line-height: 1.6; margin: -8px 0; overflow-wrap: anywhere; }
.register-entry { display: flex; align-items: center; justify-content: center; gap: 6px; color: #8ba3bc; font-size: 11px; padding-bottom: 27px; }
.register-entry button { color: #75d0ec; border: 0; background: none; font: inherit; cursor: pointer; padding: 4px; }
.register-entry button:hover { color: #b4ecff; }
.card-footer { display: flex; align-items: center; justify-content: center; gap: 7px; border-top: 1px solid #6897ba20; padding: 17px 0; color: #6d8aa4; font-size: 10px; letter-spacing: .7px; }
.small-diamond { width: 4px; height: 4px; border: 1px solid #60a6c0; transform: rotate(45deg); }
.login-aside-note { text-align: center; color: #5e7893; margin: 19px 0 0; font-size: 10px; letter-spacing: 2px; }
.login-footer { padding: 20px 4.2% 24px; color: #637d99; font-size: 10px; letter-spacing: .5px; gap: 20px; }
.footer-divider { margin: 0 10px; color: #3a566e; }
.footer-motto { color: #55718c; letter-spacing: 2px; }
.loading-spinner { width: 15px; height: 15px; border: 2px solid #ffffff50; border-top-color: #fff; border-radius: 50%; animation: spin .7s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }
@keyframes scene-breathe { 0%, 100% { opacity: .62; } 50% { opacity: .73; } }
@keyframes halo-breathe { 0%, 100% { opacity: .55; transform: scale(.96); } 50% { opacity: 1; transform: scale(1.04); } }
@keyframes resource-transmit { to { stroke-dashoffset: -1192; } }
@keyframes node-expand { 0% { transform: scale(.4); opacity: .8; } 80%, 100% { transform: scale(2.8); opacity: 0; } }
@keyframes node-breathe { 0%, 100% { opacity: .35; } 50% { opacity: 1; } }
@keyframes particle-rise { 0% { transform: translate3d(0, 0, 0); opacity: 0; } 12% { opacity: .65; } 80% { opacity: .35; } 100% { transform: translate3d(40px, -75vh, 0); opacity: 0; } }
@keyframes ambient-transmit { 0%, 7% { transform: translate3d(0, 30px, 0) rotate(-18deg); opacity: 0; } 15%, 50% { opacity: .45; } 70%, 100% { transform: translate3d(135vw, -130px, 0) rotate(-18deg); opacity: 0; } }
@keyframes brand-breathe { 0%, 100% { box-shadow: inset 0 0 16px #30b8e110, 0 0 12px #30b8e108; } 50% { box-shadow: inset 0 0 20px #30b8e125, 0 0 22px #30b8e120; } }
@keyframes card-signal { 0%, 15% { transform: translateX(-120%); opacity: 0; } 30%, 60% { opacity: .9; } 85%, 100% { transform: translateX(440%); opacity: 0; } }
@media (min-width: 1600px) { .login-main { gap: 110px; } .hero-description { font-size: 14px; } }
@media (max-width: 1150px) and (min-width: 901px) { .login-main { padding-inline: 4%; gap: 30px; grid-template-columns: minmax(0, 1fr) 340px; } .login-card { padding-inline: 27px; } .feature-item { gap: 7px; } .feature-item + .feature-item { padding-left: 9px; } .feature-item p { font-size: 9px; white-space: normal; } .hero-tagline { letter-spacing: 1px; } .eyebrow { font-size: 8px; letter-spacing: 1.5px; } }
@media (max-height: 780px) and (min-width: 901px) { .login-topbar { padding-block: 22px; } .login-main { padding-top: 8px; padding-bottom: 15px; } .feature-strip { margin-top: 16px; padding-top: 16px; } .login-heading { margin-top: 25px; margin-bottom: 24px; } .login-footer { padding-block: 14px; } }
@media (max-width: 900px) { .login-page { min-height: 100dvh; } .login-topbar { padding: 24px 6%; } .login-main { grid-template-columns: 1fr; gap: 30px; padding: 22px 7% 32px; max-width: 700px; } .hero-copy { text-align: center; } .eyebrow { justify-content: center; font-size: 8px; letter-spacing: 1.5px; } h1 { font-size: 34px; letter-spacing: 3px; } .hero-tagline { font-size: 23px; } .hero-description { font-size: 12px; } .feature-strip { margin-top: 20px; } .login-section { width: 100%; max-width: 420px; margin: 0 auto; padding: 0; } .login-card { padding-inline: 34px; } .login-footer { padding: 20px 6%; justify-content: center; text-align: center; } .footer-motto { display: none; } }
@media (max-width: 520px) { .login-topbar { padding: 22px 6%; } .brand-mark { width: 35px; height: 39px; } .brand-copy strong { font-size: 19px; } .brand-copy > span { font-size: 7px; letter-spacing: 1px; } .topbar-caption { display: none; } .login-main { padding: 20px 6% 30px; gap: 28px; } h1 { font-size: 28px; letter-spacing: 2px; } .hero-tagline { font-size: 21px; line-height: 1.65; margin-block: 12px; } .mobile-break { display: inline; } .hero-tagline > span { display: none; } .eyebrow { font-size: 7px; letter-spacing: 1px; margin-bottom: 16px; } .hero-description { font-size: 10px; letter-spacing: .2px; } .feature-strip { gap: 8px; padding-top: 17px; } .feature-item { gap: 5px; } .feature-item + .feature-item { padding-left: 8px; } .feature-number { font-size: 8px; } .feature-item h2 { font-size: 11px; letter-spacing: 1px; } .feature-item p { font-size: 9px; white-space: normal; } .login-card { padding: 24px 25px 0; } .login-heading { margin-top: 26px; } .login-footer { font-size: 8px; letter-spacing: .1px; } }
/* The landscape is anchored to the page, independent of the content and footer. */
.login-main { isolation: isolate; }
.resource-section { position: relative; min-height: 580px; display: flex; flex-direction: column; }
.hero-copy { position: relative; z-index: 1; }
.feature-strip { position: relative; z-index: 1; margin-top: 28px; padding: 22px 0 10px; background: linear-gradient(180deg, #08142600, #081426b3); }
.login-footer { z-index: 1; background: linear-gradient(180deg, transparent, #070f20c9); }
.login-footer > span { color: #8aa7c0; text-shadow: 0 1px 4px #040c1b; }
@media (min-width: 1600px) { .resource-section { min-height: 650px; } }
@media (max-height: 780px) and (min-width: 901px) { .resource-section { min-height: 510px; } .feature-strip { margin-top: 24px; padding-top: 16px; } }
@media (max-width: 900px) { .login-main { gap: 32px; } .resource-section { min-height: 0; } .resource-scene { width: 160%; left: -30%; bottom: -4vw; margin: 0; padding: 0; } .resource-illustration { animation: none; opacity: .35; } .resource-network { opacity: .35; } .feature-strip { margin-top: 25px; background: none; } .resource-particle:nth-of-type(2n) { display: none; } }
@media (max-width: 520px) { .feature-strip { margin-top: 22px; padding-top: 17px; } }
@media (prefers-reduced-motion: reduce) { .login-page *, .login-page *::before, .login-page *::after { animation: none !important; transition: none !important; } .node-ripple, .ambient-trail, .resource-particle { display: none; } }
</style>
