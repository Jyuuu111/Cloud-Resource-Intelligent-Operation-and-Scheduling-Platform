<!-- src/components/BarChart.vue -->
<template>
  <div class="chart-container" title="点击柱形查看相关集群分析">
    <canvas ref="barChartCanvas"></canvas>
  </div>
</template>

<script setup>
import {useOverviewNavigation} from '@/composables/useOverviewNavigation'
const nav=useOverviewNavigation()
import { ref, onMounted, onUnmounted } from 'vue'
import Chart from 'chart.js/auto'
import { getClusterTypes } from './overviewData'

const barChartCanvas = ref(null)
let barChartInstance = null

const initChart = (labels, data) => {
  if (!barChartCanvas.value) return
  barChartInstance = new Chart(barChartCanvas.value, {
    type: 'bar',
    data: {
      labels: labels,
      datasets: [{
        label: '数量',
        data: data,
        barPercentage: 0.6,
        borderColor: 'rgba(79, 172, 254, 0.3)',
        borderWidth: 1,
        shadowBlur: 10,
        shadowColor: 'rgba(79, 172, 254, 0.5)',
        backgroundColor(ctx) {
          const chart = ctx.chart;
          const { ctx: canvasCtx, chartArea } = chart;
          if (!chartArea) return '#4facfe';
          const gradient = canvasCtx.createLinearGradient(0, chartArea.bottom, 0, chartArea.top);
          gradient.addColorStop(0, '#0059b2');
          gradient.addColorStop(0.5, '#00f2fe');
          gradient.addColorStop(1, '#4facfe');
          return gradient;
        }
      }]
    },
    options: {
      onClick: (event,elements) => {if(elements.length)nav.go('/balance')},
      onHover: (event,elements) => {if(event.native?.target)event.native.target.style.cursor=elements.length?'pointer':'default'},
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        layout: { padding: 10 }
      },
      scales: {
        x: {
          grid: { display: false },
          ticks: { color: '#fff', font: { size: 12 } }
        },
        y: {
          grid: { color: 'rgba(255, 255, 255, 0.1)' },
          ticks: { color: '#fff', font: { size: 12 } }
        }
      }
    }
  });
}

const fetchData = async () => {
  let labels = ['专用集群', '共享集群']
  let data = [0, 0]
  try {
    const res = await getClusterTypes()
    if (res.code === 0 && Array.isArray(res.data) && res.data.length > 0) {
      labels = res.data.map(item => item.clusterType || '未分类')
      data = res.data.map(item => item.count || 0)
    }
  } catch (e) {
    console.error('获取集群类型分布失败:', e)
  }
  initChart(labels, data)
}

onMounted(() => {
  fetchData()
})

onUnmounted(() => {
  if (barChartInstance) {
    barChartInstance.destroy()
  }
})
</script>

<style scoped>
.chart-container {
  width: 90%; 
  height: 90%; 
  margin: 10px auto; /* 可选：水平居中 */
}
</style>