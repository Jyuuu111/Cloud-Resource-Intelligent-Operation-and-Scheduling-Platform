<!-- src/components/ResourceProgress.vue -->
<template>
  <div class="resource-progress-container">
    <!-- 进度条1：低风险 -->
    <div class="progress-item home-drill" role="link" tabindex="0" title="点击查看低风险告警" aria-label="查看低风险告警" @click="nav.risk('low')" @keydown.enter="nav.risk('low')" @keydown.space.prevent="nav.risk('low')">
      <div class="progress-header">
        <span class="progress-label">低风险</span>
        <span class="progress-value">{{ lowPct }}%</span>
      </div>
      <div class="progress-bar-container">
        <div class="progress-bar resource" :style="{ width: lowPct + '%' }"></div>
      </div>
    </div>

    <!-- 进度条2：中风险 -->
    <div class="progress-item home-drill" role="link" tabindex="0" title="点击查看中风险告警" aria-label="查看中风险告警" @click="nav.risk('medium')" @keydown.enter="nav.risk('medium')" @keydown.space.prevent="nav.risk('medium')">
      <div class="progress-header">
        <span class="progress-label">中风险</span>
        <span class="progress-value">{{ midPct }}%</span>
      </div>
      <div class="progress-bar-container">
        <div class="progress-bar risk-medium" :style="{ width: midPct + '%' }"></div>
      </div>
    </div>

    <!-- 进度条3：高风险 -->
    <div class="progress-item home-drill" role="link" tabindex="0" title="点击查看高风险告警" aria-label="查看高风险告警" @click="nav.risk('high')" @keydown.enter="nav.risk('high')" @keydown.space.prevent="nav.risk('high')">
      <div class="progress-header">
        <span class="progress-label">高风险</span>
        <span class="progress-value">{{ highPct }}%</span>
      </div>
      <div class="progress-bar-container">
        <div class="progress-bar risk-high" :style="{ width: highPct + '%' }"></div>
      </div>
    </div>
  </div>
</template>

<script setup>
import {useOverviewNavigation} from '@/composables/useOverviewNavigation'
const nav=useOverviewNavigation()
import { ref, onMounted } from 'vue'
import { getRiskStatistics } from './overviewData'

const lowPct = ref(0)
const midPct = ref(0)
const highPct = ref(0)

const fetchData = async () => {
  try {
    const res = await getRiskStatistics()
    if (res.code === 0 && res.data) {
      const total = res.data.total || 0
      if (total > 0) {
        lowPct.value = Math.round(res.data.lowRisk / total * 100)
        midPct.value = Math.round(res.data.mediumRisk / total * 100)
        highPct.value = Math.round(res.data.highRisk / total * 100)
      }
    }
  } catch (e) {
    console.error('获取风险统计失败:', e)
  }
}

onMounted(() => {
  fetchData()
})
</script>

<style scoped>
/* 资源占比进度条样式 */
.resource-progress-container {
  padding: 0.8rem;
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  width: 100%;
  height: 100%;
}

.progress-item {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.progress-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  color: #fff;
  font-size: 0.9rem;
  font-weight: 500;
}


.progress-value {
  background: rgba(0, 0, 0, 0.2);
  padding: 0.2rem 0.5rem;
  border-radius: 4px;
  border: 1px solid rgba(255, 255, 255, 0.1);
}

.progress-bar-container {
  width: 100%;
  height: 12px;
  background: rgba(0, 0, 0, 0.2);
  border-radius: 6px;
  border: 1px solid rgba(255, 255, 255, 0.15);
  overflow: hidden;
}

/* 科技感进度条颜色 - 使用渐变效果 */
.progress-bar {
  height: 100%;
  transition: width 1.5s ease-in-out;
  border-radius: 4px;
  position: relative;
  overflow: hidden;
}

/* 算力进度条：蓝青色渐变 */
.progress-bar.resource {
  background: linear-gradient(90deg, #0072ff, #00f2fe);
}

/* 煤炭进度条：紫色渐变 */
.progress-bar.risk-medium {
  background: linear-gradient(90deg, #9d4edd, #c77dff);
}

/* 云原生进度条：青色渐变 */
.progress-bar.risk-high {
  background: linear-gradient(90deg, #4facfe, #00f7ff);
}
</style>