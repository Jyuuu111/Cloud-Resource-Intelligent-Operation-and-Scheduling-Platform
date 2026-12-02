<template>
  <div id="app">
    <img
      src="@/assets/header.svg"
      class="header-image"
      v-if="showGlobalChrome"
    >

    <!-- 左上角：时间、日期、星期（仅在非登录/注册页显示） -->
    <div class="top-left-info" v-if="showGlobalChrome">
      <div class="time-column">
        <i class="fas fa-clock time-icon"></i>
        <span class="time">{{ currentTime }}</span>
      </div>
      <div class="date-column">
        <span class="week">{{ currentWeek }}</span>
        <span class="date">{{ currentDate }}</span>
      </div>
    </div>

    <!-- 右上角：服务入口（仅在非登录/注册页显示） -->
    <div class="top-right-user" v-if="showGlobalChrome">
      <div
        class="user-info"
        @click.stop="toggleDropdown"
        :class="{ active: isDropdownOpen }"
      >
        <div class="user-badge" aria-label="账号徽章">
          {{ userBadgeText }}
        </div>

        <div class="user-text">
          <span class="user-name">{{ displayUsername }}</span>
        </div>
      </div>

      <!-- 下拉菜单（仅保留：个人信息 + 退出） -->
      <div class="user-dropdown" v-if="isDropdownOpen" @click.stop>
        <div class="dropdown-item" @click="openProfileModal">
          <i class="fas fa-user"></i>
          <span>个人信息</span>
        </div>
        <div class="dropdown-divider"></div>
        <div class="dropdown-item logout-item" @click="logout">
          <i class="fas fa-sign-out-alt"></i>
          <span>退出登录</span>
        </div>
      </div>
    </div>

    <div class="title-overlay" v-if="showGlobalChrome">
      {{ brandName }}
    </div>

    <div
      class="content-layer"
      :style="contentLayerStyle"
    >
      <div v-if="businessRoute && !backend.ready" class="backend-gate" role="status"><h2>{{ backend.loading ? '正在连接业务数据服务…' : '业务数据暂不可用' }}</h2><p>{{ backend.error || '正在按需加载当前模块数据' }}</p><button v-if="!backend.loading" @click="retryBackend">重新连接</button></div><router-view v-else />
    </div>

    <div id="particle-container" v-if="showGlobalChrome"></div>

    <!-- =========================
         个人信息弹窗（含修改昵称/修改密码/基础操作）
         ========================= -->
    <div class="modal-mask" v-if="isProfileModalOpen" @click="closeProfileModal">
      <div class="modal-content profile-modal" @click.stop>
        <div class="modal-header">
          <h3>个人信息</h3>
          <i class="fas fa-times close-icon" @click="closeProfileModal"></i>
        </div>

        <div class="modal-body">
          <!-- 基础信息 -->
          <div class="section">
            <div class="section-title">
              <i class="fas fa-id-card"></i>
              <span>基础信息</span>
            </div>

            <!-- ✅ 昵称/服务名修改入口（如果你把 username 当昵称也可以） -->
            <div class="kv kv-action">
              <div class="k">服务名</div>
              <div class="v">{{ displayUsername }}
                <button class="mini-btn" @click="openNicknameModal">
                  修改
                </button>
              </div>
            </div>
          </div>

          <!-- 修改密码（并入个人信息里） -->
          <div class="section">
            <div class="section-title">
              <i class="fas fa-key"></i>
              <span>修改密码</span>
            </div>

            <form class="pwd-form" @submit.prevent="changePassword">
              <div class="form-item">
                <label>旧密码</label>
                <input
                  type="password"
                  v-model="oldPwd"
                  placeholder="请输入旧密码"
                  class="form-input"
                >
              </div>

              <div class="form-item">
                <label>新密码</label>
                <input
                  type="password"
                  v-model="newPwd"
                  placeholder="请输入6-20位新密码"
                  class="form-input"
                >
                <span class="error-tip" v-if="pwdError.newPwd">{{ pwdError.newPwd }}</span>
              </div>

              <div class="form-item">
                <label>确认新密码</label>
                <input
                  type="password"
                  v-model="confirmPwd"
                  placeholder="请再次输入新密码"
                  class="form-input"
                >
                <span class="error-tip" v-if="pwdError.confirmPwd">{{ pwdError.confirmPwd }}</span>
              </div>

              <div class="error-tip global-error" v-if="pwdError.global">{{ pwdError.global }}</div>

              <div class="form-btns">
                <button type="button" class="cancel-btn" @click="resetPwdForm">重置</button>
                <button type="submit" class="submit-btn">确认修改</button>
              </div>
            </form>
          </div>
        </div>

        <div class="modal-footer">
          <button class="footer-btn" @click="closeProfileModal">关闭</button>
        </div>
      </div>
    </div>

    <!-- =========================
         修改昵称弹窗（小弹窗）
         ========================= -->
    <div class="modal-mask" v-if="isNicknameModalOpen" @click="closeNicknameModal">
      <div class="modal-content nickname-modal" @click.stop>
        <div class="modal-header">
          <h3>修改昵称</h3>
          <i class="fas fa-times close-icon" @click="closeNicknameModal"></i>
        </div>

        <div class="modal-body">
          <div class="form-item">
            <label>新昵称</label>
            <input
              type="text"
              v-model="nicknameInput"
              class="form-input"
              placeholder="请输入新的昵称（2-20个字符）"
              maxlength="20"
            >
            <span class="error-tip" v-if="nicknameError">{{ nicknameError }}</span>
          </div>

          <div class="hint">
            <i class="fas fa-circle-info"></i>
            <span>昵称会用于右上角显示与账号徽章。</span>
          </div>
        </div>

        <div class="modal-footer">
          <button class="footer-btn ghost" @click="closeNicknameModal">取消</button>
          <button class="footer-btn primary" :disabled="nicknameSaving" @click="submitNickname">
            {{ nicknameSaving ? '保存中...' : '保存' }}
          </button>
        </div>
      </div>
    </div>

  </div>
</template>

<script>
import {backend,refresh} from '@/services/platform'
import {BRAND_NAME} from '@/config/branding'
import {mapState} from 'pinia'
import {useAuthStore} from '@/stores/auth'
export default {
  name: 'App',
  data() {
    return {
      backend,
      brandName: BRAND_NAME,
      currentTime: '',
      currentWeek: '',
      currentDate: '',
      timeInterval: null,

      authPageStyle: { padding: '0', overflow: 'hidden' },
      standalonePageStyle: { padding: '0', overflow: 'auto', background: '#f6f8fb' },
      normalPageStyle: { padding: '100px 20px 20px', overflow: 'auto' },

      username: '',

      isDropdownOpen: false,

      // 个人信息弹窗
      isProfileModalOpen: false,

      // 修改昵称弹窗
      isNicknameModalOpen: false,
      nicknameInput: '',
      nicknameError: '',
      nicknameSaving: false,

      // 修改密码
      oldPwd: '',
      newPwd: '',
      confirmPwd: '',
      pwdError: {
        newPwd: '',
        confirmPwd: '',
        global: ''
      }
    }
  },
  computed: {
    ...mapState(useAuthStore, ['currentUser']),
    businessRoute(){return ['/','/baselib','/balance','/dynamic','/profile','/workorder'].includes(this.$route.path)},
    isAuthPage() {
      const p = this.$route.path
      return p === '/login' || p === '/register'
    },
    isStandalonePage() {
      const p = this.$route.path
      return p === '/account' || p === '/403' || p.startsWith('/admin')
    },
    showGlobalChrome() {
      return !this.isAuthPage && !this.isStandalonePage
    },
    contentLayerStyle() {
      if (this.isAuthPage) return this.authPageStyle
      if (this.isStandalonePage) return this.standalonePageStyle
      return this.normalPageStyle
    },
    isLoggedIn() {
      return Boolean(this.currentUser)
    },
    displayUsername() {
      if (!this.isLoggedIn) return '未登录'
      return this.currentUser.username || this.currentUser.name || this.username || '管理员'
    },
    userBadgeText() {
      const raw = (this.displayUsername || '').trim()
      if (!raw || raw === '未登录') return '访'
      return raw.length <= 2 ? raw : raw.slice(-2)
    }
  },
  watch: {
    showGlobalChrome(newVal) {
      if (!newVal) {
        if (this.timeInterval) {
          clearInterval(this.timeInterval)
          this.timeInterval = null
        }
        this.isDropdownOpen = false
        this.isProfileModalOpen = false
        this.isNicknameModalOpen = false
      } else {
        this.updateDateTime()
        if (!this.timeInterval) {
          this.timeInterval = setInterval(() => this.updateDateTime(), 1000)
        }
        this.createParticles()
      }
    }
  },
  mounted() {
    this.refreshUserInfo()

    if (this.showGlobalChrome) {
      this.createParticles()
      this.updateDateTime()
      this.timeInterval = setInterval(() => this.updateDateTime(), 1000)
    }

    window.addEventListener('resize', this.handleResize)
    window.addEventListener('storage', this.onStorageChange)
    document.addEventListener('click', this.closeDropdown)
    document.addEventListener('keydown', this.handleEsc)
  },
  beforeUnmount() {
    window.removeEventListener('resize', this.handleResize)
    window.removeEventListener('storage', this.onStorageChange)
    document.removeEventListener('click', this.closeDropdown)
    document.removeEventListener('keydown', this.handleEsc)
    if (this.timeInterval) clearInterval(this.timeInterval)
  },
  methods: {
    async retryBackend(){try{await refresh()}catch(e){/* error rendered above */}},
    refreshUserInfo() {
      const u = localStorage.getItem('username') || localStorage.getItem('serviceName') || ''
      this.username = u
    },
    onStorageChange() {
      this.refreshUserInfo()
    },

    updateDateTime() {
      const now = new Date()
      this.currentTime = now.toTimeString().slice(0, 8)
      this.currentDate = `${now.getFullYear()}/${String(now.getMonth() + 1).padStart(2, '0')}/${String(now.getDate()).padStart(2, '0')}`
      const weeks = ['星期日', '星期一', '星期二', '星期三', '星期四', '星期五', '星期六']
      this.currentWeek = weeks[now.getDay()]
    },

    // 粒子效果（保持原逻辑）
    createParticles() {
      const container = document.getElementById('particle-container')
      if (!container) return
      container.innerHTML = ''

      const particlesCount = 80
      const colors = ['blue', 'purple', 'cyan']

      for (let i = 0; i < particlesCount; i++) {
        const particle = document.createElement('div')
        particle.classList.add('particle')

        const randomColor = colors[Math.floor(Math.random() * colors.length)]
        particle.classList.add(randomColor)

        const size = Math.random() * 6 + 2
        particle.style.width = `${size}px`
        particle.style.height = `${size}px`
        particle.style.left = `${Math.random() * 100}%`
        particle.style.top = `${Math.random() * 100}%`

        const duration = Math.random() * 15 + 10
        const delay = Math.random() * 5
        particle.style.animation = `particleFloat ${duration}s ease-in-out ${delay}s infinite`

        container.appendChild(particle)
      }

      setTimeout(this.createConnections, 100)
    },
    createConnections() {
      const container = document.getElementById('particle-container')
      if (!container) return

      const particles = container.querySelectorAll('.particle')

      for (let i = 0; i < particles.length - 1; i++) {
        if (Math.random() > 0.3) continue

        for (let j = i + 1; j < particles.length; j++) {
          const p1 = particles[i]
          const p2 = particles[j]

          const rect1 = p1.getBoundingClientRect()
          const rect2 = p2.getBoundingClientRect()

          const x1 = rect1.left + rect1.width / 2
          const y1 = rect1.top + rect1.height / 2
          const x2 = rect2.left + rect2.width / 2
          const y2 = rect2.top + rect2.height / 2

          const distance = Math.sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2)

          if (distance < 200) {
            const connection = document.createElement('div')
            connection.classList.add('connection')

            const angle = (Math.atan2(y2 - y1, x2 - x1) * 180) / Math.PI
            connection.style.width = `${distance}px`
            connection.style.left = `${x1}px`
            connection.style.top = `${y1}px`
            connection.style.transform = `rotate(${angle}deg)`
            connection.style.opacity = (0.7 - distance / 200) * 0.5

            const duration = Math.random() * 5 + 3
            const delay = Math.random() * 2
            connection.style.animation = `connectionPulse ${duration}s ease-in-out ${delay}s infinite`

            container.appendChild(connection)
          }
        }
      }
    },
    handleResize() {
      if (this.showGlobalChrome) this.createParticles()
    },

    // 下拉/弹窗控制
    toggleDropdown() {
      if (!this.isLoggedIn) return
      this.isDropdownOpen = !this.isDropdownOpen
    },
    closeDropdown() {
      this.isDropdownOpen = false
    },
    handleEsc(e) {
      if (e.key !== 'Escape') return
      this.isDropdownOpen = false
      this.isProfileModalOpen = false
      this.isNicknameModalOpen = false
    },

    openProfileModal() {
      this.isDropdownOpen = false
      this.$router.push('/account')
    },
    closeProfileModal() {
      this.isProfileModalOpen = false
    },

    // 修改昵称弹窗
    openNicknameModal() {
      this.nicknameError = ''
      this.nicknameInput = (this.displayUsername && this.displayUsername !== '未登录')
        ? this.displayUsername
        : ''
      this.isNicknameModalOpen = true
    },
    closeNicknameModal() {
      this.isNicknameModalOpen = false
      this.nicknameError = ''
      this.nicknameSaving = false
    },
    validateNickname(name) {
      const v = (name || '').trim()
      if (!v) return '昵称不能为空'
      if (v.length < 2) return '昵称至少2个字符'
      if (v.length > 20) return '昵称最多20个字符'
      return ''
    },
    async submitNickname() {
      if (this.nicknameSaving) return

      const err = this.validateNickname(this.nicknameInput)
      if (err) {
        this.nicknameError = err
        return
      }

      const newName = this.nicknameInput.trim()
      if (newName === this.username) {
        this.nicknameError = '新昵称与当前一致'
        return
      }

      this.nicknameSaving = true
      this.nicknameError = ''

      try {
        // ✅ 预留接口：按你后端实际修改
        // POST /api/auth/change-nickname  { nickname: "xxx" }
        const res = await this.$axios.post('/api/auth/change-nickname', {
          nickname: newName
        })

        if (res?.data?.code === 200) {
          // ✅ 本地同步：避免刷新前显示旧值
          this.username = newName
          localStorage.setItem('username', newName)
          localStorage.setItem('serviceName', newName)

          this.closeNicknameModal()
          alert('昵称修改成功')
        } else {
          this.nicknameError = res?.data?.msg || '昵称修改失败'
        }
      } catch (e) {
        this.nicknameError = e?.response?.data?.msg || '网络异常，请稍后重试'
        // eslint-disable-next-line no-console
        console.error('修改昵称失败：', e)
      } finally {
        this.nicknameSaving = false
      }
    },

    // 退出
    async logout() {
      try{await useAuthStore().logout()}catch{ /* the store still clears the local session */ }

      this.refreshUserInfo()
      this.isDropdownOpen = false
      this.isProfileModalOpen = false
      this.isNicknameModalOpen = false
      this.$router.push('/login')
    },
    logoutFromProfile() {
      this.logout()
    },

    clearLocalCache() {
      const keep = {
        isLoggedIn: localStorage.getItem('isLoggedIn'),
        loginTime: localStorage.getItem('loginTime'),
        username: localStorage.getItem('username'),
        serviceName: localStorage.getItem('serviceName')
      }

      localStorage.clear()

      Object.keys(keep).forEach((k) => {
        if (keep[k] !== null && keep[k] !== undefined) localStorage.setItem(k, keep[k])
      })

      alert('本地缓存已清理')
    },

    // 修改密码
    resetPwdForm() {
      this.oldPwd = ''
      this.newPwd = ''
      this.confirmPwd = ''
      this.pwdError = { newPwd: '', confirmPwd: '', global: '' }
    },
    validatePwdForm() {
      let ok = true
      this.pwdError = { newPwd: '', confirmPwd: '', global: '' }

      const oldPwd = this.oldPwd.trim()
      const newPwd = this.newPwd.trim()
      const confirmPwd = this.confirmPwd

      if (!oldPwd) {
        this.pwdError.global = '请输入旧密码'
        ok = false
      }
      if (newPwd.length < 6 || newPwd.length > 20) {
        this.pwdError.newPwd = '新密码长度必须在6-20位之间'
        ok = false
      }
      if (newPwd !== confirmPwd) {
        this.pwdError.confirmPwd = '两次输入的新密码不一致'
        ok = false
      }
      if (oldPwd && newPwd && oldPwd === newPwd) {
        this.pwdError.global = '新密码不能与旧密码相同'
        ok = false
      }
      return ok
    },
    async changePassword() {
      if (!this.validatePwdForm()) return

      try {
        const response = await this.$axios.post('/api/auth/change-password', {
          oldPassword: this.oldPwd,
          newPassword: this.newPwd,
          confirmPassword: this.confirmPwd
        })

        if (response?.data?.code === 200) {
          alert('密码修改成功，请重新登录')
          this.logout()
        } else {
          this.pwdError.global = response?.data?.msg || '密码修改失败'
        }
      } catch (error) {
        this.pwdError.global = error?.response?.data?.msg || '网络异常，请稍后重试'
        // eslint-disable-next-line no-console
        console.error('修改密码失败：', error)
      }
    }
  }
}
</script>

<style>
@import url('https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0-beta3/css/all.min.css');

/* 你原有样式基础上增加少量新样式，其余保持一致 */
#app {
  position: relative;
  min-height: 100vh;
  width: 100%;
  overflow: hidden;
  font-size: 16px;
  margin: 0;
  padding: 0;
}

.header-image {
  display: block;
  width: calc(100% - 40px);
  height: 27px;
  margin: 20px 20px 0;
  z-index: 100;
  position: relative;
  object-fit: fill;
  box-sizing: border-box;
}

/* 左上角时间区域 */
.top-left-info {
  position: absolute;
  top: 6px;
  left: 75px;
  z-index: 101;
  color: white;
  display: flex;
  gap: 25px;
  align-items: center;
}

.time-column { display: flex; align-items: center; gap: 12px; }
.time-icon { font-size: 16px; color: #fff; text-shadow: 0 0 8px rgba(0, 229, 255, 0.5); }
.time { font-family: 'Courier New', Courier, monospace; font-weight: bold; font-size: 21px; line-height: 1; letter-spacing: 2px; }
.date-column { display: flex; flex-direction: column; gap: 8px; }
.week, .date { font-size: 10px; text-align: left; }

/* 右上角服务信息 */
.top-right-user {
  position: absolute;
  top: 2px;
  right: 75px;
  z-index: 101;
  color: white;
  display: flex;
  align-items: center;
  gap: 14px;
}

.user-info {
  display: flex;
  align-items: center;
  gap: 10px;
  cursor: pointer;
  padding: 6px 10px;
  border-radius: 10px;
  transition: border-color 0.2s, background-color 0.2s;
}

.user-info.active,
.user-info:hover {
  border-color: rgba(0, 234, 255, 0.22);
}

/* 徽章：蓝色圆形 + 文本 */
.user-badge {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  display: grid;
  place-items: center;
  font-size: 11px;
  font-weight: 800;
  letter-spacing: 1px;
  color: rgba(255, 255, 255, 0.95);
  background: rgba(0, 234, 255, 0.22);
  border: 1px solid rgba(0, 234, 255, 0.30);
  box-shadow: 0 0 14px rgba(0, 234, 255, 0.12);
}

.user-text { display: flex; flex-direction: column; }
.user-name { font-size: 12px; font-weight: bold; letter-spacing: 1px; }

/* 下拉菜单 */
.user-dropdown {
  position: absolute;
  top: 50px;
  right: 0;
  width: 160px;
  background-color: rgba(10, 20, 40, 0.95);
  border-radius: 10px;
  box-shadow: 0 4px 20px rgba(0, 234, 255, 0.18);
  border: 1px solid rgba(0, 234, 255, 0.18);
  z-index: 999;
  padding: 8px 0;
}

.dropdown-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 15px;
  color: rgba(255, 255, 255, 0.9);
  font-size: 12px;
  cursor: pointer;
  transition: background-color 0.2s;
}
.dropdown-item:hover { background-color: rgba(0, 234, 255, 0.1); }

.dropdown-divider {
  height: 1px;
  background-color: rgba(255, 255, 255, 0.1);
  margin: 5px 0;
}

.logout-item { color: #ff6b6b; }
.logout-item:hover { background-color: rgba(255, 107, 107, 0.1); }

/* 标题覆盖层样式 */
.title-overlay {
  position: absolute;
  left: 50%;
  top: 12px;
  transform: translateX(-50%);
  z-index: 101;
  color: white;
  font-size: 32px;
  font-weight: bold;
  letter-spacing: 4px;
  margin: 0;
}

.content-layer {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  z-index: 100;
  pointer-events: auto;
  font-size: 18px;
  box-sizing: border-box;
}

/* 粒子容器样式 */
#particle-container {
  position: fixed;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  pointer-events: none;
  z-index: 50;
  overflow: hidden;
  margin: 0;
  padding: 0;
}

.particle { position: absolute; border-radius: 30%; pointer-events: none; }
.particle.blue {
  background-color: rgba(66, 133, 244, 0.8);
  box-shadow: 0 0 5px rgba(66, 133, 244, 0.8),
              0 0 10px rgba(66, 133, 244, 0.5),
              0 0 15px rgba(66, 133, 244, 0.3);
}
.particle.purple {
  background-color: rgba(156, 39, 176, 0.7);
  box-shadow: 0 0 5px rgba(156, 39, 176, 0.8),
              0 0 10px rgba(156, 39, 176, 0.5),
              0 0 15px rgba(156, 39, 176, 0.3);
}
.particle.cyan {
  background-color: rgba(0, 191, 255, 0.7);
  box-shadow: 0 0 5px rgba(0, 191, 255, 0.8),
              0 0 10px rgba(0, 191, 255, 0.5),
              0 0 15px rgba(0, 191, 255, 0.3);
}

.connection {
  position: absolute;
  background: linear-gradient(to right, transparent, rgba(66, 133, 244, 0.5), transparent);
  height: 1px;
  pointer-events: none;
  transform-origin: left center;
  box-shadow: 0 0 3px rgba(66, 133, 244, 0.5);
}

@keyframes particleFloat {
  0%, 100% { transform: translate(0, 0) scale(0.5); opacity: 0; }
  25% { transform: translate(20px, -15px) scale(1.2); opacity: 0.9; }
  50% { transform: translate(40px, 10px) scale(0.8); opacity: 0.5; }
  75% { transform: translate(20px, 25px) scale(1.1); opacity: 0.7; }
}

@keyframes connectionPulse {
  0%, 100% { opacity: 0.2; transform: scaleX(0.1); }
  50% { opacity: 0.6; transform: scaleX(1); }
}

/* 弹窗通用样式 */
.modal-mask {
  position: fixed;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  background-color: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 9999;
}

.modal-content {
  width: 520px;
  max-width: calc(100vw - 40px);
  background-color: rgba(10, 20, 40, 0.98);
  border-radius: 10px;
  border: 1px solid rgba(0, 234, 255, 0.3);
  box-shadow: 0 0 20px rgba(0, 234, 255, 0.2);
  color: white;
}

.nickname-modal{
  width: 420px;
}

.modal-header {
  padding: 15px 20px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.1);
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.modal-header h3 { font-size: 16px; font-weight: bold; }

.close-icon {
  font-size: 16px;
  cursor: pointer;
  color: rgba(255, 255, 255, 0.7);
  transition: color 0.2s;
}
.close-icon:hover { color: #fff; }

.modal-body { padding: 18px 20px; }

.modal-footer {
  padding: 12px 20px 16px;
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  border-top: 1px solid rgba(255,255,255,0.08);
}

.footer-btn{
  padding: 8px 14px;
  border-radius: 8px;
  border: 1px solid rgba(0, 234, 255, 0.22);
  color: rgba(255,255,255,0.92);
  cursor: pointer;
  background: rgba(0, 234, 255, 0.16);
}
.footer-btn:hover{ background: rgba(0, 234, 255, 0.22); }
.footer-btn:disabled{ opacity: 0.6; cursor: not-allowed; }

.footer-btn.ghost{
  background: rgba(255,255,255,0.08);
  border-color: rgba(255,255,255,0.14);
}
.footer-btn.ghost:hover{
  background: rgba(255,255,255,0.12);
}

.footer-btn.primary{
  background: rgba(0, 234, 255, 0.22);
  border-color: rgba(0, 234, 255, 0.28);
}
.footer-btn.primary:hover{
  background: rgba(0, 234, 255, 0.28);
}

.section { margin-bottom: 18px; }
.section-title{
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 13px;
  font-weight: 700;
  margin-bottom: 10px;
  color: rgba(255,255,255,0.92);
  opacity: 0.95;
}
.section-title i{
  color: rgba(0, 234, 255, 0.9);
  text-shadow: 0 0 10px rgba(0, 234, 255, 0.18);
}

.kv{
  display: grid;
  grid-template-columns: 90px 1fr;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 10px;
  background: rgba(255,255,255,0.05);
  border: 1px solid rgba(255,255,255,0.08);
  margin-bottom: 10px;
}
.k{ font-size: 12px; opacity: 0.8; }
.v{ font-size: 12px; font-weight: 700; }
.v-row{
  display:flex;
  align-items:center;
  justify-content: space-between;
  gap: 10px;
}
.v-strong{ font-weight: 800; }

.mini-btn{
  height: 28px;
  padding: 0 10px;
  border-radius: 8px;
  border: 1px solid rgba(0, 234, 255, 0.22);
  background: rgba(0, 234, 255, 0.10);
  color: rgba(255,255,255,0.92);
  cursor: pointer;
}
.mini-btn:hover{
  background: rgba(0, 234, 255, 0.16);
}

/* 表单 */
.pwd-form { display: flex; flex-direction: column; gap: 12px; }
.form-item { display: flex; flex-direction: column; gap: 6px; }
.form-item label { font-size: 12px; color: rgba(255, 255, 255, 0.8); }

.form-input {
  padding: 10px 12px;
  border-radius: 6px;
  border: 1px solid rgba(0, 234, 255, 0.2);
  background-color: rgba(255, 255, 255, 0.05);
  color: white;
  font-size: 12px;
  outline: none;
}
.form-input:focus {
  border-color: rgba(0, 234, 255, 0.5);
  box-shadow: 0 0 5px rgba(0, 234, 255, 0.2);
}

.error-tip { font-size: 11px; color: #ff6b6b; margin-top: 3px; }
.global-error { text-align: center; padding: 5px 0; }

.form-btns { display: flex; gap: 10px; margin-top: 4px; }
.cancel-btn, .submit-btn {
  flex: 1;
  padding: 10px;
  border-radius: 6px;
  border: none;
  font-size: 12px;
  cursor: pointer;
  transition: all 0.2s;
}
.cancel-btn {
  background-color: rgba(255, 255, 255, 0.1);
  color: rgba(255, 255, 255, 0.8);
}
.cancel-btn:hover { background-color: rgba(255, 255, 255, 0.15); }

.submit-btn {
  background-color: rgba(0, 234, 255, 0.2);
  color: white;
  border: 1px solid rgba(0, 234, 255, 0.3);
}
.submit-btn:hover {
  background-color: rgba(0, 234, 255, 0.3);
  box-shadow: 0 0 8px rgba(0, 234, 255, 0.2);
}

/* 基础操作 */
.action-row{
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
}
.action-btn{
  height: 38px;
  border-radius: 10px;
  border: 1px solid rgba(255,255,255,0.10);
  background: rgba(255,255,255,0.06);
  color: rgba(255,255,255,0.92);
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  transition: background 0.2s ease, border-color 0.2s ease;
}
.action-btn:hover{
  background: rgba(0, 234, 255, 0.10);
  border-color: rgba(0, 234, 255, 0.18);
}
.action-btn.danger{
  border-color: rgba(255,107,107,0.22);
}
.action-btn.danger:hover{
  background: rgba(255,107,107,0.12);
  border-color: rgba(255,107,107,0.28);
}
.action-hint{
  margin-top: 10px;
  font-size: 12px;
  opacity: 0.78;
  display: flex;
  align-items: center;
  gap: 10px;
}
.hint{
  margin-top: 10px;
  font-size: 12px;
  opacity: 0.78;
  display: flex;
  align-items: center;
  gap: 10px;
}

* { margin: 0; padding: 0; box-sizing: border-box; }
</style>

<style scoped>.backend-gate{margin:60px auto;padding:32px;max-width:700px;text-align:center;background:#0d223e;border:1px solid #17678d;color:#d5edff}.backend-gate button{padding:10px 22px;background:#087fe5;color:white;border:0;border-radius:4px;cursor:pointer}</style>
