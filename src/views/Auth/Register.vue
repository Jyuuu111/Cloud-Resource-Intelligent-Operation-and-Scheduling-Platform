<template>
  <div class="auth-container">
    <!-- ✅ 全屏统一背景层（与登录页一致） -->
    <div class="bg-layer">
      <div class="grid-bg"></div>
      <div class="vignette"></div>
    </div>


    <!-- 居中卡片 -->
    <div class="center">
      <div class="auth-card">
        <div class="auth-header">
          <h1 class="title">
            <span class="title-gradient">账号注册</span>
          </h1>
          <p class="subtitle">创建您的平台账号</p>
        </div>

        <form class="auth-form" @submit.prevent="handleRegister">
          <!-- 1) 服务名 -->
          <div class="form-group">
            <label class="form-label">服务名</label>
            <div class="input-wrapper">
              <i class="icon fa fa-user"></i>
              <input
                type="text"
                v-model.trim="username"
                class="form-input"
                placeholder="3-16位字母/数字"
                autocomplete="username"
                required
              />
            </div>
            <p v-if="username && !isUsernameValid" class="error-text">
              服务名需为3-16位字母/数字组合
            </p>
          </div>

          <!-- 2) 手机号 -->
          <div class="form-group">
            <label class="form-label">手机号</label>
            <div class="input-wrapper">
              <i class="icon fa fa-phone"></i>
              <input
                type="tel"
                v-model.trim="phone"
                class="form-input"
                placeholder="请输入11位手机号"
                autocomplete="tel"
                required
              />
            </div>
            <p v-if="phone && !isPhoneValid" class="error-text">
              手机号格式不正确
            </p>
          </div>

          <!-- 3) 密码（严格：小写+大写+数字+特殊字符，>=12位） -->
          <div class="form-group">
            <label class="form-label">密码</label>
            <div class="input-wrapper">
              <i class="icon fa fa-lock"></i>
              <input
                type="password"
                v-model="password"
                class="form-input"
                placeholder="≥12位，含大小写字母+数字+特殊字符"
                autocomplete="new-password"
                required
              />
            </div>

            <div v-if="password" class="password-strength">
              <div class="strength-label">强度</div>
              <div class="strength-bars">
                <div class="strength-bar" :class="getPasswordStrengthClass()"></div>
              </div>
            </div>

            <p v-if="password && !isPasswordValid" class="error-text">
              密码至少12位，必须包含小写、大写、数字和特殊字符
            </p>
          </div>

          <!-- 4) 确认密码 -->
          <div class="form-group">
            <label class="form-label">确认密码</label>
            <div class="input-wrapper">
              <i class="icon fa fa-lock"></i>
              <input
                type="password"
                v-model="confirmPassword"
                class="form-input"
                placeholder="请再次输入密码"
                autocomplete="new-password"
                required
              />
            </div>
            <p v-if="confirmPassword && password !== confirmPassword" class="error-text">
              两次密码输入不一致
            </p>
          </div>

          <!-- 5) 图形验证码（✅ 2字母+4数字，全部清晰；服务只输入4位数字） -->
          <div class="form-group">
            <label class="form-label">图形验证码</label>

            <div class="captcha-row">
              <div class="input-wrapper captcha-input">
                <i class="icon fa fa-shield"></i>
                <input
                  type="text"
                  v-model.trim="imgCaptcha"
                  class="form-input"
                  placeholder="图中含字母，请忽略，仅输入4位数字"
                  inputmode="numeric"
                  maxlength="4"
                  @input="onImgCaptchaInput"
                  required
                />
              </div>

              <div class="captcha-box" @click="refreshCaptcha" title="点击刷新验证码">
                <canvas ref="captchaCanvas" width="150" height="44"></canvas>
                <div class="captcha-refresh">
                  <i class="fa fa-refresh"></i>
                </div>
              </div>
            </div>

            <p class="tip-text">提示：按从左到右输入数字顺序</p>

            <p v-if="imgCaptcha && !isImgCaptchaValid" class="error-text">
              图形验证码错误，请重试或点击图片刷新
            </p>
          </div>

          <!-- 6) 短信验证码 -->
          <div class="form-group">
            <label class="form-label">短信验证码</label>

            <div class="sms-row">
              <div class="input-wrapper sms-input">
                <i class="icon fa fa-commenting-o"></i>
                <input
                  type="text"
                  v-model.trim="smsCode"
                  class="form-input"
                  placeholder="请输入6位验证码"
                  inputmode="numeric"
                  maxlength="6"
                  :disabled="!canInputSms"
                  @input="onSmsInput"
                  required
                />
              </div>

              <button
                type="button"
                class="sms-btn"
                :disabled="!canSendSms"
                @click="sendSmsCode"
              >
                <span v-if="smsCountdown === 0">获取验证码</span>
                <span v-else>{{ smsCountdown }}s</span>
              </button>
            </div>

            <p v-if="smsCode && !isSmsCodeFormatValid" class="error-text">
              短信验证码应为6位数字
            </p>

          </div>

          <!-- 操作区 -->
          <div class="form-actions">
            <a href="/login" class="link">已有账号？立即登录</a>

            <button type="submit" class="tech-btn" :disabled="!isFormValid">
              <span>完成注册</span>
              <i class="fa fa-arrow-right ml-2"></i>
            </button>
          </div>

        </form>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'

const router = useRouter()

/* ====== 表单字段 ====== */
const username = ref('')
const phone = ref('')
const password = ref('')
const confirmPassword = ref('')

/* ====== 图形验证码：展示 2字母+4数字（共6位），校验仅4位数字 ====== */
const captchaCanvas = ref(null)
const captchaMixed = ref('')   // 6位：2字母+4数字（顺序随机）
const captchaDigits = ref('')  // 从 captchaMixed 中按顺序提取出的4位数字（真实校验值）
const imgCaptcha = ref('')     // 服务输入（仅数字4位）

/* ====== 短信验证码 ====== */
const smsCode = ref('')
const smsCountdown = ref(0)
let smsTimer = null

/* ====== 校验 ====== */
const isUsernameValid = computed(() => /^[a-zA-Z0-9]{3,16}$/.test(username.value))
const isPhoneValid = computed(() => /^1[3-9]\d{9}$/.test(phone.value))

// ✅ 高强度密码（小写+大写+数字+特殊字符，>=12）
const isPasswordValid = computed(() =>
  /^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[^\w\s]).{12,}$/.test(password.value)
)

const isImgCaptchaValid = computed(() => imgCaptcha.value.length === 4 && imgCaptcha.value === captchaDigits.value)
const isSmsCodeFormatValid = computed(() => /^\d{6}$/.test(smsCode.value))

const canSendSms = computed(() => isPhoneValid.value && isImgCaptchaValid.value && smsCountdown.value === 0)
const canInputSms = computed(() => isImgCaptchaValid.value)

const isFormValid = computed(() => {
  return (
    isUsernameValid.value &&
    isPhoneValid.value &&
    isPasswordValid.value &&
    confirmPassword.value &&
    password.value === confirmPassword.value &&
    isImgCaptchaValid.value &&
    isSmsCodeFormatValid.value
  )
})

/* ====== 输入限制：只允许数字 ====== */
const onImgCaptchaInput = () => {
  imgCaptcha.value = (imgCaptcha.value || '').replace(/\D/g, '').slice(0, 4)
}
const onSmsInput = () => {
  smsCode.value = (smsCode.value || '').replace(/\D/g, '').slice(0, 6)
}

/* ====== 密码强度（UI） ====== */
const getPasswordStrengthClass = () => {
  if (!isPasswordValid.value) return 'weak'
  if (password.value.length >= 16) return 'strong'
  return 'medium'
}

/* ====== 验证码生成：2字母 + 4数字，随机组合 ====== */
const digitPool = ['2','3','4','5','6','7','8','9'] // 避免0/1
const letterPool = 'ABCDEFGHJKLMNPQRSTUVWXYZ'       // 大写更易辨认，去掉I/O

const randomDigits = (len = 4) => {
  let s = ''
  for (let i = 0; i < len; i++) s += digitPool[Math.floor(Math.random() * digitPool.length)]
  return s
}
const randomLetters = (len = 2) => {
  let s = ''
  for (let i = 0; i < len; i++) s += letterPool[Math.floor(Math.random() * letterPool.length)]
  return s
}
const shuffleArray = (arr) => {
  const a = [...arr]
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1))
    ;[a[i], a[j]] = [a[j], a[i]]
  }
  return a
}

/* ====== 绘制：2字母+4数字都清晰（同等可见度） ====== */
const drawCaptchaMixed = (mixedText) => {
  const canvas = captchaCanvas.value
  if (!canvas) return
  const ctx = canvas.getContext('2d')
  const w = canvas.width
  const h = canvas.height

  // 离屏（绘制后再轻微扭曲）
  const off = document.createElement('canvas')
  off.width = w
  off.height = h
  const octx = off.getContext('2d')

  // 背景
  const bg = octx.createLinearGradient(0, 0, w, h)
  bg.addColorStop(0, 'rgba(10, 17, 40, 0.96)')
  bg.addColorStop(1, 'rgba(6, 12, 32, 0.96)')
  octx.fillStyle = bg
  octx.fillRect(0, 0, w, h)

  // 少量噪点（不影响清晰度）
  for (let i = 0; i < 35; i++) {
    const alpha = 0.05 + Math.random() * 0.06
    octx.fillStyle = `rgba(255,255,255,${alpha})`
    octx.beginPath()
    octx.arc(Math.random() * w, Math.random() * h, Math.random() * 1.0 + 0.2, 0, Math.PI * 2)
    octx.fill()
  }

  // 少量干扰线
  for (let i = 0; i < 2; i++) {
    octx.strokeStyle = `rgba(0, 234, 255, ${0.10 + Math.random() * 0.10})`
    octx.lineWidth = 1
    octx.beginPath()
    const y1 = 10 + Math.random() * 8
    const y2 = 26 + Math.random() * 8
    octx.moveTo(0, y1)
    octx.bezierCurveTo(w * 0.35, y2, w * 0.65, y1, w, y2)
    octx.stroke()
  }

  // ✅ 画6位字符：2字母+4数字，全部清晰
  const chars = mixedText.split('')
  const len = chars.length

  const leftPad = 10
  const rightPad = 10
  const usableW = w - leftPad - rightPad
  const step = usableW / len

  const fontName = '"Segoe UI", Arial'
  for (let i = 0; i < len; i++) {
    const ch = chars[i]
    const x = leftPad + i * step + (Math.random() * 2 - 1)
    const y = h / 2 + (Math.random() * 2 - 1)
    const rot = (Math.random() * 0.20 - 0.10)
    const fs = 22 + Math.floor(Math.random() * 6) // 22~27（字母/数字同级清晰）

    octx.save()
    octx.translate(x, y)
    octx.rotate(rot)
    octx.font = `900 ${fs}px ${fontName}`
    octx.textBaseline = 'middle'

    // 数字和字母都清晰：只是色相略区分
    const isDigit = /\d/.test(ch)
    const g = octx.createLinearGradient(-10, -10, 30, 30)
    if (isDigit) {
      g.addColorStop(0, 'rgba(0, 234, 255, 0.98)')
      g.addColorStop(1, 'rgba(123, 97, 255, 0.96)')
    } else {
      g.addColorStop(0, 'rgba(255, 183, 3, 0.95)')   // 字母偏暖色但仍科技感
      g.addColorStop(1, 'rgba(0, 234, 255, 0.92)')
    }
    octx.fillStyle = g

    octx.shadowColor = 'rgba(0, 234, 255, 0.22)'
    octx.shadowBlur = 7

    octx.fillText(ch, 0, 0)
    octx.lineWidth = 1.1
    octx.strokeStyle = 'rgba(255,255,255,0.22)'
    octx.strokeText(ch, 0, 0)

    octx.restore()
  }

  // ✅ 轻微波形扭曲（仍可读）
  const img = octx.getImageData(0, 0, w, h)
  const out = ctx.createImageData(w, h)

  const amplitude = 3.5
  const freq = 1.1
  const node = Math.random() * Math.PI * 2

  for (let y = 0; y < h; y++) {
    const shift = Math.floor(Math.sin((y / h) * Math.PI * 2 * freq + node) * amplitude)
    for (let x = 0; x < w; x++) {
      const sx = (x + shift + w) % w
      const si = (y * w + sx) * 4
      const di = (y * w + x) * 4
      out.data[di] = img.data[si]
      out.data[di + 1] = img.data[si + 1]
      out.data[di + 2] = img.data[si + 2]
      out.data[di + 3] = img.data[si + 3]
    }
  }

  ctx.putImageData(out, 0, 0)

  // 边框
  ctx.strokeStyle = 'rgba(0, 234, 255, 0.25)'
  ctx.lineWidth = 1
  ctx.strokeRect(0.5, 0.5, w - 1, h - 1)
}

const refreshCaptcha = () => {
  const digits = randomDigits(4)
  const letters = randomLetters(2)

  // ✅ 2字母+4数字 → 随机组合成6位
  const mixed = shuffleArray([...digits.split(''), ...letters.split('')]).join('')

  captchaMixed.value = mixed
  captchaDigits.value = mixed.replace(/\D/g, '') // ✅ 按从左到右提取数字（4位）
  drawCaptchaMixed(mixed)

  imgCaptcha.value = ''
  smsCode.value = ''
}

/* ====== 短信验证码（演示版） ====== */
const sendSmsCode = async () => {
  if (!canSendSms.value) return

  smsCountdown.value = 60
  if (smsTimer) clearInterval(smsTimer)
  smsTimer = setInterval(() => {
    smsCountdown.value -= 1
    if (smsCountdown.value <= 0) {
      smsCountdown.value = 0
      clearInterval(smsTimer)
      smsTimer = null
    }
  }, 1000)

  alert('验证码已发送（演示）。实际项目请接入短信服务。')
}

/* ====== 注册提交 ====== */
const handleRegister = async () => {
  if (!isFormValid.value) return
  alert('当前账号由授权管理员统一绑定角色与区域，自助注册尚未开放，未创建账号。')
  router.push('/login')
}

/* ====== 粒子背景 ====== */
const particlesRef = ref(null)
let particleTimer = null

const createParticles = () => {
  const root = particlesRef.value
  if (!root) return
  root.innerHTML = ''
  const count = 55

  for (let i = 0; i < count; i++) {
    const p = document.createElement('div')
    p.className = 'particle'
    p.style.left = `${Math.random() * 100}%`
    p.style.top = `${Math.random() * 100}%`
    const size = Math.random() * 2.6 + 1.2
    p.style.width = `${size}px`
    p.style.height = `${size}px`
    p.style.animationDuration = `${Math.random() * 10 + 7}s`
    p.style.animationDelay = `${Math.random() * 4}s`
    p.style.opacity = `${Math.random() * 0.55 + 0.25}`
    root.appendChild(p)
  }
}

onMounted(() => {
  createParticles()
  particleTimer = setInterval(createParticles, 12000)
  refreshCaptcha()
})

onUnmounted(() => {
  if (particleTimer) clearInterval(particleTimer)
  if (smsTimer) clearInterval(smsTimer)
})
</script>

<style scoped>
/* ✅ 背景：与登录页一致（radial + grid + vignette） */
.auth-container {
  position: relative;
  width: 100vw;
  height: 100vh;
  overflow: hidden;
  background:
    radial-gradient(900px 600px at 20% 30%, rgba(0, 234, 255, 0.18), transparent 60%),
    radial-gradient(900px 600px at 80% 60%, rgba(123, 97, 255, 0.14), transparent 55%),
    linear-gradient(135deg, #0a1128 0%, #122350 100%);
}

.bg-layer {
  position: absolute;
  inset: 0;
  z-index: 0;
  pointer-events: none;
}

.grid-bg {
  position: absolute;
  inset: 0;
  background-image:
    linear-gradient(rgba(0, 234, 255, 0.08) 1px, transparent 1px),
    linear-gradient(90deg, rgba(0, 234, 255, 0.08) 1px, transparent 1px);
  background-size: 30px 30px;
  opacity: 0.9;
}

.vignette {
  position: absolute;
  inset: 0;
  background: radial-gradient(circle at 50% 50%, transparent 55%, rgba(0,0,0,0.35) 100%);
  opacity: 0.55;
}



@keyframes float {
  0% { transform: translateY(0) translateX(0); opacity: 0.25; }
  55% { opacity: 0.85; }
  100% { transform: translateY(-110vh) translateX(140px); opacity: 0; }
}

/* 居中 */
.center {
  position: relative;
  z-index: 2;
  width: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
}

/* 卡片 */
.auth-card {
  width: 420px;
  padding: 38px;
  border-radius: 16px;
  background: rgba(10, 17, 40, 0.72);
  border: 1px solid rgba(0, 234, 255, 0.22);
  backdrop-filter: blur(12px);
  box-shadow: 0 0 28px rgba(0, 234, 255, 0.14);
}

.auth-header { margin-bottom: 22px; }

.title {
  margin: 0 0 10px;
  font-size: 24px;
  letter-spacing: 1px;
}

.title-gradient {
  background: linear-gradient(90deg, #00eaff, #7b61ff);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
  text-shadow: 0 0 10px rgba(0, 234, 255, 0.25);
}

.subtitle {
  margin: 0;
  font-size: 13px;
  color: rgba(200, 245, 255, 0.6);
}

/* 表单 */
.auth-form { display: flex; flex-direction: column; gap: 16px; }
.form-group { display: flex; flex-direction: column; gap: 8px; }

.form-label {
  font-size: 13px;
  font-weight: 700;
  color: rgba(224, 230, 241, 0.95);
  letter-spacing: 1px;
}

.input-wrapper {
  position: relative;
  border: 1px solid rgba(0, 234, 255, 0.26);
  border-radius: 10px;
  transition: all 0.25s ease;
  background: rgba(10, 17, 40, 0.35);
}

.input-wrapper:focus-within {
  border-color: rgba(0, 234, 255, 0.75);
  box-shadow: 0 0 14px rgba(0, 234, 255, 0.18);
}

.icon {
  position: absolute;
  left: 14px;
  top: 50%;
  transform: translateY(-50%);
  color: rgba(136, 146, 176, 0.95);
}

.form-input {
  width: 100%;
  padding: 13px 14px 13px 44px;
  border: none;
  border-radius: 10px;
  font-size: 14px;
  color: rgba(224, 230, 241, 0.95);
  background: transparent;
  outline: none;
}

.form-input::placeholder { color: rgba(136,146,176,0.55); }

.error-text {
  color: rgba(248, 113, 113, 0.95);
  font-size: 12px;
  line-height: 1.35;
}

.tip-text {
  color: rgba(200, 245, 255, 0.55);
  font-size: 12px;
}

/* 图形验证码 */
.captcha-row{
  display: grid;
  grid-template-columns: 1fr 170px;
  gap: 10px;
  align-items: center;
}

.captcha-box{
  position: relative;
  height: 44px;
  border-radius: 10px;
  overflow: hidden;
  border: 1px solid rgba(0, 234, 255, 0.26);
  background: rgba(10, 17, 40, 0.35);
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
}

.captcha-box canvas{ display: block; }

.captcha-refresh{
  position: absolute;
  right: 8px;
  top: 50%;
  transform: translateY(-50%);
  color: rgba(200, 245, 255, 0.85);
  font-size: 12px;
  padding: 4px 6px;
  border-radius: 8px;
  background: rgba(0, 234, 255, 0.10);
  border: 1px solid rgba(0, 234, 255, 0.16);
}

/* 短信验证码 */
.sms-row{
  display: grid;
  grid-template-columns: 1fr 120px;
  gap: 10px;
  align-items: center;
}

.sms-btn{
  height: 44px;
  border-radius: 10px;
  border: 1px solid rgba(0, 234, 255, 0.22);
  background: rgba(10, 17, 40, 0.45);
  color: rgba(200, 245, 255, 0.95);
  cursor: pointer;
  transition: all 0.25s ease;
  font-weight: 700;
  letter-spacing: 0.5px;
}

.sms-btn:hover{
  transform: translateY(-1px);
  box-shadow: 0 10px 22px rgba(0, 234, 255, 0.12);
}

.sms-btn:disabled{
  opacity: 0.55;
  cursor: not-allowed;
  transform: none;
  box-shadow: none;
}

/* 密码强度 */
.password-strength {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 4px;
}

.strength-label {
  color: rgba(200, 245, 255, 0.55);
  font-size: 12px;
  letter-spacing: 1px;
}

.strength-bars {
  flex: 1;
  height: 6px;
  border-radius: 999px;
  background: rgba(255,255,255,0.06);
  border: 1px solid rgba(0, 234, 255, 0.10);
  overflow: hidden;
}

.strength-bar {
  height: 100%;
  border-radius: 999px;
  transition: width 0.25s ease;
  background: linear-gradient(90deg, rgba(0,234,255,0.9), rgba(123,97,255,0.85));
  box-shadow: 0 0 14px rgba(0, 234, 255, 0.18);
}
.strength-bar.weak { width: 33%; }
.strength-bar.medium { width: 66%; }
.strength-bar.strong { width: 100%; }

/* 操作区 */
.form-actions {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin-top: 4px;
}

.link {
  color: #00eaff;
  font-size: 12px;
  text-decoration: none;
  transition: all 0.25s ease;
  white-space: nowrap;
}
.link:hover {
  color: #66e0ff;
  text-shadow: 0 0 6px rgba(0, 234, 255, 0.35);
}

.tech-btn {
  padding: 12px 18px;
  background: linear-gradient(90deg, #00eaff, #7b61ff);
  color: white;
  border: none;
  border-radius: 10px;
  font-size: 14px;
  font-weight: 800;
  cursor: pointer;
  transition: all 0.25s ease;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 8px 20px rgba(0, 234, 255, 0.14);
}

.tech-btn:hover {
  transform: translateY(-2px);
  box-shadow: 0 12px 26px rgba(0, 234, 255, 0.22);
}

.tech-btn:disabled {
  opacity: 0.55;
  cursor: not-allowed;
  transform: none;
  box-shadow: none;
}

.hint {
  margin-top: 2px;
  display: flex;
  gap: 10px;
  align-items: center;
  padding: 10px 12px;
  border-radius: 12px;
  background: rgba(0, 234, 255, 0.08);
  border: 1px solid rgba(0, 234, 255, 0.16);
  color: rgba(200, 245, 255, 0.9);
  font-size: 12px;
  line-height: 1.4;
}
.hint i { color: rgba(0, 234, 255, 0.9); }

.ml-2 { margin-left: 8px; }

@media (max-width: 480px) {
  .auth-card { width: 100%; padding: 26px 20px; }
  .form-actions { flex-direction: column; align-items: stretch; }
  .tech-btn { width: 100%; }
  .link { text-align: center; }
  .captcha-row, .sms-row { grid-template-columns: 1fr; }
  .sms-btn { width: 100%; }
  .captcha-box { width: 100%; }
}
</style>
