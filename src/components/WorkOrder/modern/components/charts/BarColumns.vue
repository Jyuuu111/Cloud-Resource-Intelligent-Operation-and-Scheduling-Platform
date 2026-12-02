<template>
  <BaseChart :option="option" />
</template>

<script setup>
/** 柱状图（含堆叠）：用于三节点负载偏斜分布、各分区风险等级等 */
import { computed } from 'vue'
import BaseChart from './BaseChart.vue'
import { buildOption, categoryAxis, palette, seriesColors, valueAxis, withAlpha } from '../../config/chartTheme'

const props = defineProps({
  categories: { type: Array, default: () => [] },
  series: { type: Array, default: () => [] }, // [{ name, data, color? }]
  unit: { type: String, default: '' },
  stack: { type: Boolean, default: false }
})

const option = computed(() =>
  buildOption({
    legend: { show: props.series.length > 1 },
    tooltip: { axisPointer: { type: 'shadow' }, valueFormatter: (v) => `${v}${props.unit}` },
    grid: { top: props.series.length > 1 ? 32 : 16 },
    xAxis: categoryAxis({ data: props.categories }),
    yAxis: valueAxis(),
    series: props.series.map((item, index) => {
      const color = item.color || seriesColors[index % seriesColors.length]
      return {
        name: item.name,
        type: 'bar',
        stack: props.stack ? 'total' : undefined,
        data: item.data,
        barWidth: props.stack ? '46%' : 14,
        itemStyle: {
          borderRadius: props.stack ? 0 : [4, 4, 0, 0],
          color: {
            type: 'linear',
            x: 0,
            y: 0,
            x2: 0,
            y2: 1,
            colorStops: [
              { offset: 0, color },
              { offset: 1, color: withAlpha(color, 0.35) }
            ]
          }
        }
      }
    })
  })
)
</script>
