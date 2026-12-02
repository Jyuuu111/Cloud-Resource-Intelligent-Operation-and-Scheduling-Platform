<template>
  <div class="image-container">
    <div class="stats-item">
      <img src="@/assets/11.svg" alt="低风险服务" class="item-img" />
        <div class="stats-content">
        <div class="stats-label">最近观测日<br>低风险服务</div>
        <div class="stats-number">{{ formatNumber(summary.low) }}</div>
      </div>
    </div>

    <div class="stats-item">
      <img src="@/assets/21.svg" alt="低风险服务" class="item-img" />
        <div class="stats-content">
        <div class="stats-label">最近观测日<br>中风险服务</div>
        <div class="stats-number">{{ formatNumber(summary.medium) }}</div>
      </div>
    </div>

    <div class="stats-item">
      <img src="@/assets/22.svg" alt="低风险服务" class="item-img" />
        <div class="stats-content">
        <div class="stats-label">最近观测日<br>高风险服务</div>
        <div class="stats-number">{{ formatNumber(summary.high) }}</div>
      </div>
    </div>
  </div>
</template>

<script setup>
defineProps({
  summary: { type: Object, default: () => ({ low: 0, medium: 0, high: 0 }) },
})

const formatNumber = value => Number(value || 0).toLocaleString('zh-CN')
</script>

<style scoped>
/* 外层容器：水平排列 + 整体居中 + 响应式换行 */
.image-container {
  display: flex; /* 让子元素水平排列 */
  align-items: center;
  justify-content: center;
  gap: 2rem; /* 三个图片之间的间距（可根据需求调整） */
  height: 100%;
  width: 100%;
}

.stats-item {
  position: relative;
  width: 10%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  min-width: 150px;
}

.item-img { width: 100%; height: 100%; object-fit: contain; }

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
  margin-bottom: 8px;
  letter-spacing: 2px;
}

.stats-number {
  font-size: 30px;
  font-weight: bold;
  color: #ffffff;
  text-shadow: 0 0 15px rgba(0, 247, 255, 1);
  letter-spacing: 3px;
  margin-bottom: 54px;
}



</style>
