<template>
  <div class="conter">
    <!-- 左侧导航菜单容器 -->
    <div class="navigation-container left">
      <ul class="nav-list">
        <li class="nav-item" v-for="(route, index) in leftRoutes" :key="index">
          <router-link
            :to="route.to"
            :class="{ active: route.to === currentPath }"
            class="tech-btn"
          >
            <i :class="route.icon" class="icon-mr"></i>
            {{ route.text }}
          </router-link>
        </li>
      </ul>
    </div>

    <!-- 右侧导航菜单容器 -->
    <div class="navigation-container right">
      <ul class="nav-list">
        <li class="nav-item" v-for="(route, index) in rightRoutes" :key="index">
          <router-link
            :to="route.to"
            :class="{ active: route.to === currentPath }"
            class="tech-btn"
          >
            <i :class="route.icon" class="icon-mr"></i>
            {{ route.text }}
          </router-link>
        </li>
      </ul>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'

// 获取当前路由路径，用于激活状态判断
const route = useRoute()
const currentPath = computed(() => route.path)

/* ---------- 导航数据，分左右两组 ---------- */
const leftRoutes = [
  { to: '/', text: '首页', icon: 'fa fa-home' },
  { to: '/balance', text: '负载偏斜分析', icon: 'fa fa-balance-scale' },
  { to: '/dynamic', text: '动态服务', icon: 'fa fa-line-chart' }
]

const rightRoutes = [
  { to: '/profile', text: '服务画像分析', icon: 'fa fa-user-circle' },
  { to: '/baselib', text: '基础库', icon: 'fa fa-database' },
  { to: '/workorder', text: '工单管理', icon: 'fa fa-tasks' }
]
</script>

<style scoped>
/* 导航容器定位基础 */
.conter {
  position: relative;
  width: 100%;
  height: auto;
}

/* 导航容器定位 */
.navigation-container {
  position: absolute;
  top: -36px;
  width: auto;
}

.left { left: 30px; }
.right { right: 30px; }

/* 横向导航列表 */
.nav-list {
  display: flex;
  align-items: center;
  list-style: none;
  padding: 0;
  margin: 0;
  gap: 8px;
  flex-wrap: wrap;
}

/* 图标间距 */
.icon-mr {
  margin-right: 8px;
  width: 16px;
  text-align: center;
}

/* 按钮样式 */
.tech-btn {
  display: inline-block;
  padding: 10px 20px;
  text-decoration: none;
  color: #e0e0ff;
  font-size: 14px;
  position: relative;
  border-radius: 6px;
  background: rgba(17, 40, 66, 0.6);
  backdrop-filter: blur(6px);
  transition: all 0.3s ease;
  border: none;
  z-index: 1;
  overflow: hidden;
}

.tech-btn::before,
.tech-btn::after {
  content: '';
  position: absolute;
  inset: 0;
  border-radius: 6px;
  z-index: -1;
  transition: all 0.3s ease;
  opacity: 0;
}

.tech-btn::before {
  padding: 1px;
  background: linear-gradient(135deg, #00c8ff, #165dff, #7b61ff);
  -webkit-mask: linear-gradient(#fff 0 0) content-box, linear-gradient(#fff 0 0);
  -webkit-mask-composite: xor;
  mask-composite: exclude;
}

.tech-btn::after {
  background: linear-gradient(135deg,
    rgba(0, 200, 255, 0.1) 0%,
    rgba(22, 93, 255, 0.1) 50%,
    rgba(123, 97, 255, 0.1) 100%);
}

/* 悬停/激活状态 */
.nav-item a:hover {
  background: rgba(17, 40, 66, 0.8);
  transform: translateY(-1px);
}

.nav-item a:hover::before,
.nav-item a.active::before {
  opacity: 1;
  background: linear-gradient(135deg, #00e5ff, #4d84ff, #a28bff);
  box-shadow: 0 0 15px rgba(0, 200, 255, 0.3);
}

.nav-item a:hover::after,
.nav-item a.active::after {
  opacity: 1;
  background: linear-gradient(135deg,
    rgba(0, 200, 255, 0.2) 0%,
    rgba(22, 93, 255, 0.2) 50%,
    rgba(123, 97, 255, 0.2) 100%);
}

.nav-item a.active {
  background: rgba(17, 40, 66, 0.95);
  color: #fff;
}

.nav-item a.active::before {
  box-shadow: 0 0 20px rgba(0, 200, 255, 0.45);
  animation: borderPulse 2s infinite;
}

@keyframes borderPulse {
  0% { box-shadow: 0 0 15px rgba(0, 200, 255, 0.45); }
  50% { box-shadow: 0 0 25px rgba(0, 200, 255, 0.65); }
  100% { box-shadow: 0 0 15px rgba(0, 200, 255, 0.45); }
}
</style>