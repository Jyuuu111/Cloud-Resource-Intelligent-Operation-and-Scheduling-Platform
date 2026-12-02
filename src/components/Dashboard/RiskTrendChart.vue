<!-- src/components/RiskTrendChart.vue -->
<template>
  <div ref="lineChartRef" class="line-chart" title="响应时延及CPU利用率负载偏斜度来自后端同源仿真采样"></div>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import * as echarts from 'echarts'
import { getLatencyTrend } from './overviewData'

const lineChartRef = ref(null)
let lineChart = null

const initLineChart = (latencyData, utilizationData, clusterName) => {
  if (!lineChartRef.value) return

  lineChart = echarts.init(lineChartRef.value)

  const hours = Array.from({ length: 24 }, (_, i) =>
    String(i).padStart(2, '0') + ':00'
  )

  const option = {
    backgroundColor: 'transparent',
    title: clusterName ? {
      text: clusterName,
      left: 'center',
      top: '2%',
      textStyle: { color: 'rgba(255,255,255,0.7)', fontSize: 11 }
    } : undefined,
    tooltip: {
      trigger: 'axis',
      backgroundColor: 'rgba(10, 25, 47, 0.85)',
      borderColor: '#00f2fe',
      borderWidth: 1,
      textStyle: { color: '#fff', fontSize: 12 },
      padding: 8,
      axisPointer: {
        type: 'line',
        lineStyle: { color: 'rgba(0, 242, 254, 0.5)' }
      }
    },
    legend: {
      data: ['CPU利用率负载偏斜度', '响应时延负载偏斜度'],
      textStyle: { color: '#fff', fontSize: 12 },
      top: '10%',
      left: 'center',
      itemWidth: 15,
      itemHeight: 8
    },
    grid: {
      left: '2%',
      right: '5%',
      bottom: '5%',
      top: '24%',
      containLabel: true
    },
    xAxis: {
      type: 'category',
      boundaryGap: false,
      data: hours,
      axisLine: { lineStyle: { color: 'rgba(120, 255, 255, 0.5)' } },
      axisLabel: { color: 'rgba(255, 255, 255, 0.9)', fontSize: 11, margin: 10 },
      axisTick: { show: false },
      splitLine: { show: true, lineStyle: { color: 'rgba(120, 255, 255, 0.1)', type: 'dashed' } }
    },
    yAxis: {
      type: 'value',
      axisLine: { lineStyle: { color: 'rgba(120, 255, 255, 0.5)' } },
      axisLabel: { color: 'rgba(255, 255, 255, 0.9)', fontSize: 12, margin: 15, formatter: '{value}%' },
      splitLine: { lineStyle: { color: 'rgba(120, 255, 255, 0.1)' } },
      nameTextStyle: { color: '#fff', fontSize: 12 }
    },
    series: [
      {
        name: 'CPU利用率负载偏斜度',
        type: 'line',
        data: utilizationData,
        smooth: true,
        symbol: 'circle',
        symbolSize: 6,
        showSymbol: false,
        lineStyle: { width: 3, color: '#ff4d6d' },
        itemStyle: {
          color: '#ff4d6d',
          borderColor: '#fff',
          borderWidth: 2,
          shadowColor: 'rgba(255, 77, 109, 0.5)',
          shadowBlur: 5
        },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(255, 77, 109, 0.3)' },
            { offset: 1, color: 'rgba(255, 77, 109, 0.01)' }
          ])
        }
      },
      {
        name: '响应时延负载偏斜度',
        type: 'line',
        data: latencyData,
        smooth: true,
        symbol: 'circle',
        symbolSize: 6,
        showSymbol: false,
        lineStyle: { width: 3, color: '#00f2fe' },
        itemStyle: {
          color: '#00f2fe',
          borderColor: '#fff',
          borderWidth: 2,
          shadowColor: 'rgba(0, 242, 254, 0.5)',
          shadowBlur: 5
        },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(0, 242, 254, 0.3)' },
            { offset: 1, color: 'rgba(0, 242, 254, 0.01)' }
          ])
        }
      }
    ]
  }

  lineChart.setOption(option)
  window.addEventListener('resize', handleResize)
}

const fetchData = async () => {
  // 默认空数据兜底
  let latencyData = Array(24).fill(null)
  let utilizationData = Array(24).fill(null)
  let clusterName = ''
  try {
    const res = await getLatencyTrend()
    if (res.code === 0 && res.data && res.data.id) {
      clusterName = res.data.clusterName || ''
      // 提取24小时负载偏斜度数据，null 值填充为 0
      latencyData = Array.from({ length: 24 }, (_, i) => {
        const v = res.data['latencyBalance' + String(i).padStart(2, '0')]
        return v !== null && v !== undefined ? Number(v) : null
      })
      utilizationData = Array.from({ length: 24 }, (_, i) => {
        const v = res.data['utilizationBalance' + String(i).padStart(2, '0')]
        return v !== null && v !== undefined ? Number(v) : null
      })
    }
  } catch (e) {
    console.error('获取响应时延趋势数据失败:', e)
  }
  initLineChart(latencyData, utilizationData, clusterName)
}

const handleResize = () => {
  if (lineChart) {
    lineChart.resize()
  }
}

onMounted(() => {
  fetchData()
})

onUnmounted(() => {
  if (lineChart) {
    lineChart.dispose()
  }
  window.removeEventListener('resize', handleResize)
})
</script>

<style scoped>
.line-chart {
  width: 100%;
  height: 100%;
}
</style>