<template>
  <div class="stats-container">
    <!-- 左：运维中心数量 -->
    <div class="stats-item home-drill" role="link" tabindex="0" title="点击查看运维中心覆盖的服务档案（进入基础库）" aria-label="查看运维中心覆盖的服务档案（进入基础库）" @click="nav.base('office')" @keydown.enter="nav.base('office')" @keydown.space.prevent="nav.base('office')">
      <img src="@/assets/11.svg" alt="运维中心背景" class="stats-bg" />
      <div class="stats-content">
        <div class="stats-label">运维中心数量</div>
        <div class="stats-number">{{ officeCount ? officeCount.toLocaleString() : '—' }}</div>
      </div>
    </div>

    <!-- 中：集群数量 -->
    <div class="stats-item home-drill" role="link" tabindex="0" title="点击查看集群关联数据" aria-label="查看集群关联数据" @click="nav.base('clusters')" @keydown.enter="nav.base('clusters')" @keydown.space.prevent="nav.base('clusters')">
      <img src="@/assets/11.svg" alt="集群背景" class="stats-bg" />
      <div class="stats-content">
        <div class="stats-label">集群数量</div>
        <div class="stats-number">{{ areaCount.toLocaleString() }}</div>
      </div>
    </div>

    <!-- 右：服务数量 -->
    <div class="stats-item home-drill" role="link" tabindex="0" title="点击查看服务数据" aria-label="查看服务数据" @click="nav.base('services')" @keydown.enter="nav.base('services')" @keydown.space.prevent="nav.base('services')">
      <img src="@/assets/11.svg" alt="服务背景" class="stats-bg" />
      <div class="stats-content">
        <div class="stats-label">服务数量</div>
        <div class="stats-number">{{ serviceCount.toLocaleString() }}</div>
      </div>
    </div>
  </div>
</template>

<script setup>
import {useOverviewNavigation} from '@/composables/useOverviewNavigation'
const nav=useOverviewNavigation()
import { ref, onMounted } from 'vue'
import { getAreaStatistics } from './overviewData'

const officeCount = ref(0)
const areaCount = ref(0)
const serviceCount = ref(0)

const fetchData = async () => {
  try {
    const res = await getAreaStatistics()
    if (res.code === 0 && res.data) {
      officeCount.value = res.data.totalCenters || 0
      areaCount.value = res.data.totalClusters || 0
      serviceCount.value = res.data.totalServices || 0
    }
  } catch (e) {
    console.error('获取统计数据失败:', e)
  }
}

onMounted(() => {
  fetchData()
})
</script>

<style scoped>
.stats-container {
  display: flex;
  justify-content: space-between;
  align-items: center;
  width: 100%;
  height: 100%;
  padding: 0 20px;
  box-sizing: border-box;
  gap: 12px; /* 三块之间留点间距 */
}

.stats-item {
  position: relative;
  width: 32%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
}

.stats-bg {
  width: 80%;
  height: 80%;
  object-fit: contain;
  opacity: 0.9;
}

.stats-content {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  text-align: center;
  padding: 20px;
  box-sizing: border-box;
}

.stats-label {
  font-size: 20px;
  font-weight: bold;
  color: #00f7ff;
  text-shadow: 0 0 10px rgba(0, 247, 255, 0.8);
  margin-bottom: 5px;
  letter-spacing: 2px;
}

.stats-number {
  font-size: 30px;
  font-weight: bold;
  color: #ffffff;
  text-shadow: 0 0 15px rgba(0, 247, 255, 1);
  letter-spacing: 3px;
  margin-bottom: 60px; /* 你原来的布局保留 */
}
</style>
<style scoped>
.stats-container{padding:0;gap:10px}.stats-item{width:auto;flex:1;min-width:0;height:100%;border:1px solid #37728b60;border-radius:9px;background:linear-gradient(135deg,#18415a80,#12263e99);box-shadow:inset 0 1px #75d4e720}.stats-bg{display:none}.stats-content{position:static;align-items:flex-start;padding:15px 18px;gap:8px}.stats-label{color:#8bb3c9;font-size:12px;letter-spacing:1px;text-shadow:none;margin:0;font-weight:400}.stats-number{font:600 31px/1.1 'Segoe UI',sans-serif;color:#ddf7ff;text-shadow:0 0 20px #5cdde033;letter-spacing:0;margin:0}.stats-item:hover{border-color:#62b6cc99}
</style>
