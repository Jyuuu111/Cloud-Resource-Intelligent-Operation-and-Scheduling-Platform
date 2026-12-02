<template>
  <BaseChart :option="option" />
</template>

<script setup>
/** 折线 / 面积趋势图：支持多条序列、平滑、渐变面积 */
import { computed } from 'vue'
import BaseChart from './BaseChart.vue'
import {
  areaGradient,
  buildOption,
  categoryAxis,
  palette,
  seriesColors,
  valueAxis
} from '../../config/chartTheme'

const props = defineProps({
  labels: { type: Array, default: () => [] },
  series: { type: Array, default: () => [] }, // [{ name, data, color? }]
  unit: { type: String, default: '' },
  smooth: { type: Boolean, default: true },
  area: { type: Boolean, default: true },
  showLegend: { type: Boolean, default: true },
  yMax: { type: [Number, String], default: null },
  /** 在指定类目上画一条「预测起点」竖线 */
  splitLabel: { type: String, default: '' }
})

const option = computed(() =>
  buildOption({
    legend: { textStyle: { color: palette.text2, fontSize: 13 }, show: props.showLegend && props.series.length > 1 },
    grid: { top: props.showLegend && props.series.length > 1 ? 30 : 16 },
    tooltip: {
      valueFormatter: (value) => `${Number(value).toFixed(1)}${props.unit}`
    },
    xAxis: categoryAxis({ data: props.labels, boundaryGap: false, axisLabel: {color: palette.text3, fontSize: 13} }),
    yAxis: valueAxis({ max: props.yMax, axisLabel: { color: palette.text3, fontSize: 13 } }),
    series: props.series.map((item, index) => {
      const color = item.color || seriesColors[index % seriesColors.length]
      return {
        name: item.name,
        type: 'line',
        data: item.data,
        smooth: props.smooth,
        symbol: 'circle',
        symbolSize: 4,
        showSymbol: false,
        lineStyle: { width: 2, color, shadowColor: color, shadowBlur: 10 },
        itemStyle: { color },
        areaStyle: props.area ? { color: areaGradient(color) } : undefined,
        markLine:
          props.splitLabel && index === 0
            ? {
                silent: true,
                symbol: 'none',
                label: {
                  formatter: '预测起点',
                  color: palette.cyan,
                  fontSize: 10,
                  position: 'insideEndTop'
                },
                lineStyle: { color: palette.cyan, type: 'dashed', width: 1, opacity: 0.7 },
                data: [{ xAxis: props.splitLabel }]
              }
            : undefined
      }
    })
  })
)
</script>
