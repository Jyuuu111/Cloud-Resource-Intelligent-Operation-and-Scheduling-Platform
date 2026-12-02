<template>
  <BaseChart :option="option" />
</template>

<script setup>
/** 横向条形排行：用于集群类别 / 各区对比这类「排名」型数据 */
import { computed } from 'vue'
import BaseChart from './BaseChart.vue'
import { buildOption, palette, withAlpha } from '../../config/chartTheme'

const props = defineProps({
  items: { type: Array, default: () => [] }, // [{ name, value, color? }]
  unit: { type: String, default: '' },
  color: { type: String, default: palette.cyanDeep }
})

const option = computed(() => {
  const items = [...props.items].sort((a, b) => a.value - b.value)
  return buildOption({
    legend: { show: false },
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      valueFormatter: (value) => `${value}${props.unit}`
    },
    grid: { left: 4, right: 46, top: 6, bottom: 2, containLabel: true },
    xAxis: { type: 'value', show: false },
    yAxis: {
      type: 'category',
      data: items.map((item) => item.name),
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: palette.text2, fontSize: 14 }
    },
    series: [
      {
        type: 'bar',
        data: items.map((item) => ({
          value: item.value,
          itemStyle: {
            borderRadius: [0, 4, 4, 0],
            color: {
              type: 'linear',
              x: 0,
              y: 0,
              x2: 1,
              y2: 0,
              colorStops: [
                { offset: 0, color: withAlpha(item.color || props.color, 0.25) },
                { offset: 1, color: item.color || props.color }
              ]
            }
          }
        })),
        barWidth: 10,
        showBackground: true,
        backgroundStyle: { color: 'rgba(36, 54, 94, 0.35)', borderRadius: 4 },
        label: {
          show: true,
          position: 'right',
          color: palette.cyan,
          fontSize: 13,
          formatter: `{c}${props.unit}`
        }
      }
    ]
  })
})
</script>
