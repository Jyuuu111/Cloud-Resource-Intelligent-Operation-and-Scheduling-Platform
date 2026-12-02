<!-- src/components/Dashboard/placement_method.vue -->
<template>
  <div ref="chartContainer" class="chart-container" title="点击扇区或图例，查看该业务类别服务"></div>
</template>

<script setup>
import {useOverviewNavigation} from '@/composables/useOverviewNavigation'
const nav=useOverviewNavigation()
import { ref, onMounted, onUnmounted } from 'vue'
import * as echarts from 'echarts'
import trafficIcon from '@/assets/traffic3.svg'
import { getServiceCategorySummary } from './overviewData'

const chartContainer = ref(null)
let chart = null
let jumpInterval = null

const initSportsAnalysisPie = (rawData) => {
  if (!chartContainer.value) return

  chart = echarts.init(chartContainer.value)

  // 将接口数据映射为饼图数据
  const total = rawData.reduce((s, v) => s + v.value, 0)
  const chartData = rawData.map(item => ({
    ...item,
    value: +(item.value / total * 100).toFixed(2),
    rawBytes: item.value
  }))

  const colors = [
    ["#00E5FF", "#0072ff"],
    ["#1DE9B6", "#00BFA5"],
    ["#536DFE", "#3949AB"],
    ["#FF6E40", "#D84315"],
    ["#FFD600", "#FFAB00"]
  ]

  const option = {
    backgroundColor: "transparent",
    tooltip: {
      trigger: "item",
      formatter: params => {
        const percent = params.value + "%"
        const bytes = (params.data.rawBytes ?? 0).toLocaleString()
        return `${params.name}<br/>占比: ${percent}<br/>数量: ${bytes}`
      }
    },
    legend: {
      selectedMode: true,
      orient: "vertical",
      right: 26,
      itemGap: 15,
      top: "center",
      textStyle: { color: "#fff", fontSize: 12 }
    },
    series: [
      {
        type: "pie",
        radius: ["40%", "70%"],
        center: ["36%", "49%"],
        animationDuration: 6,
        animationEasing: "cubicOut",
        animationDelay: idx => idx * 10,
        data: chartData.map((item, idx) => {
          const gradient = colors[idx % colors.length]
          return {
            ...item,
            itemStyle: {
              color: new echarts.graphic.LinearGradient(0, 0, 1, 1, [
                { offset: 0, color: gradient[0] },
                { offset: 1, color: gradient[1] }
              ])
            }
          }
        }),
        label: {
          show: true,
          color: "#E0E6F1",
          fontSize: 12,
          formatter: "{d}%"
        },
        labelLine: { lineStyle: { color: "#3A80F7" } },
        itemStyle: {
          borderRadius: 6,
          borderColor: "#0F1325",
          borderWidth: 2
        },
        emphasis: {
          scale: false
        }
      }
    ],
    graphic: [
      {
        id: "centerIcon",
        type: "image",
        left: "32%",
        top: "28%",
        style: { image: trafficIcon, width: 40, height: 40 }
      }
    ]
  }

  chart.setOption(option)
  chart.on('click', params => {if(params.componentType==='series' && params.name)nav.category(params.name)})
  chart.on('legendselectchanged', params => {chart.dispatchAction({type:'legendAllSelect'});nav.category(params.name)})

  // 中心图标动画
  let topPos = 38
  let direction = -1
  jumpInterval = setInterval(() => {
    topPos += direction * 0.2
    if (topPos <= 36 || topPos >= 40) direction *= -1
    chart.setOption({
      graphic: { id: "centerIcon", top: topPos + "%" }
    })
  }, 50)

  window.addEventListener('resize', handleResize)
}

const fetchData = async () => {
  // 默认静态数据作为兜底
  let rawData = [
    { value: 1256, name: '在线推理' },
    { value: 832, name: '批量计算' },
    { value: 645, name: '数据处理' },
    { value: 421, name: '定时任务' },
    { value: 268, name: '通用服务' }
  ]
  try {
    const res = await getServiceCategorySummary()
    if (res.code === 0 && Array.isArray(res.data) && res.data.length > 0) {
      rawData = res.data.map(item => ({
        name: item.serviceCategory || '未分类',
        value: item.total || 0
      }))
    }
  } catch (e) {
    console.error('获取服务分类数据失败:', e)
  }
  initSportsAnalysisPie(rawData)
}

const handleResize = () => {
  if (chart) {
    chart.resize()
  }
}

onMounted(() => {
  fetchData()
})

onUnmounted(() => {
  if (jumpInterval) {
    clearInterval(jumpInterval)
  }
  if (chart) {
    chart.dispose()
  }
  window.removeEventListener('resize', handleResize)
})
</script>

<style scoped>
.chart-container {
  width: 100%;
  height: 90%;
  margin: 10px auto;
}
</style>