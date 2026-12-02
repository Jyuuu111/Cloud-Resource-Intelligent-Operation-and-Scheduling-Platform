<!-- Resource gauges share three equal-width slots and resize with their card. -->
<template>
  <div ref="dashboardChartRef" class="dashboard-chart" title="按后端服务档案的任务排队、自动伸缩、多副本标识统计"></div>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import * as echarts from 'echarts'
import { getServiceTypes } from './overviewData'

const dashboardChartRef = ref(null)
let dashboardChart = null, resizeObserver = null, resizeFrame = 0, active = false
let ratios = [0, 0, 0]
const clamp = (value, min, max) => Math.max(min, Math.min(max, value))
const gauges = [
  { name: '批处理服务', title: '批处理服务占比', key: 'batchRatio', colors: [[0.35, '#FF7D00'], [0.6, '#FF4500'], [1, '#CC3700']] },
  { name: '自动伸缩服务', title: '自动伸缩服务占比', key: 'autoscalingRatio', colors: [[0.28, '#00CF95'], [0.6, '#00B74A'], [1, '#009E3E']] },
  { name: '多副本服务', title: '多副本服务占比', key: 'replicatedRatio', colors: [[0.2, '#007BFF'], [0.5, '#0056b3'], [1, '#003f7f']] }
]

function renderDashboard() {
  const el = dashboardChartRef.value
  if (!active || !el || el.clientWidth < 10 || el.clientHeight < 10) return
  if (!dashboardChart) dashboardChart = echarts.init(el)
  dashboardChart.resize()
  const width = dashboardChart.getWidth(), height = dashboardChart.getHeight()
  const slotWidth = width / gauges.length
  // Radius must fit its own column as well as the available height. A height-only
  // percentage can push the first and last gauge outside the canvas.
  const radius = Math.max(1, Math.min(slotWidth / 2 - 8, (height - 32) / 2 - 6))
  const centerY = Math.min(height * 0.46, height - 30 - radius)
  const lineWidth = clamp(Math.round(radius * 0.11), 5, 10)
  const centers = gauges.map((_, index) => slotWidth * (index + 0.5))
  dashboardChart.setOption({
    backgroundColor: 'transparent',
    animationDuration: 450,
    title: gauges.map((gauge, index) => ({
      text: gauge.title, left: centers[index], top: height - 25,
      textAlign: 'center', padding: 0,
      textStyle: { color: '#fff', fontSize: clamp(Math.round(slotWidth / 12), 11, 13), fontWeight: 'normal' }
    })),
    series: gauges.map((gauge, index) => ({
      name: gauge.name, type: 'gauge', center: [centers[index], centerY], radius,
      startAngle: 225, endAngle: -45, min: 0, max: 100, splitNumber: 5,
      axisLine: { lineStyle: { width: lineWidth, color: gauge.colors } },
      axisTick: { show: false },
      splitLine: { show: true, length: clamp(Math.round(radius * 0.12), 4, 9), lineStyle: { color: '#fff', width: 1 } },
      axisLabel: {
        show: true, distance: clamp(Math.round(radius * 0.18), 7, 15), color: '#fff', fontSize: radius < 55 ? 9 : 10,
        formatter: value => value === 0 || value === 100 ? String(value) : ''
      },
      pointer: { show: true, length: '70%', width: clamp(Math.round(radius * 0.07), 2, 4) },
      itemStyle: { color: '#fff' },
      detail: {
        show: true, offsetCenter: [0, 0], color: '#fff', fontSize: clamp(Math.round(radius * 0.32), 13, 18),
        formatter: () => ratios[index] == null ? '暂无' : `${ratios[index]}%`, fontWeight: 'bold'
      },
      data: [{ value: ratios[index], name: '' }]
    }))
  }, { notMerge: true })
}

function scheduleResize() {
  if (resizeFrame) cancelAnimationFrame(resizeFrame)
  resizeFrame = requestAnimationFrame(() => { resizeFrame = 0; renderDashboard() })
}

async function fetchData() {
  try {
    const res = await getServiceTypes()
    if (res.code === 0 && res.data) ratios = gauges.map(gauge => res.data[gauge.key] ?? null)
  } catch (error) {
    console.error('获取服务类型占比失败:', error)
  }
  renderDashboard()
}

onMounted(() => {
  active = true
  resizeObserver = new ResizeObserver(scheduleResize)
  resizeObserver.observe(dashboardChartRef.value)
  window.addEventListener('resize', scheduleResize)
  fetchData()
})
onUnmounted(() => {
  active = false
  resizeObserver?.disconnect()
  if (resizeFrame) cancelAnimationFrame(resizeFrame)
  window.removeEventListener('resize', scheduleResize)
  dashboardChart?.dispose()
  dashboardChart = null
})
</script>

<style scoped>
.dashboard-chart { width: 100%; height: 100%; min-width: 0; min-height: 0; flex: 1; }
</style>
