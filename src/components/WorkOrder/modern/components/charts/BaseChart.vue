<template>
  <div ref="host" class="base-chart" :style="{ height }"></div>
</template>

<script setup>
/**
 * BaseChart —— 全站唯一的 ECharts 容器
 * ------------------------------------------------------------------
 * 只做三件事：初始化、响应式 setOption、随容器尺寸重绘。
 * 不关心任何业务语义，业务图表组件把 option 算好传进来即可。
 */
import { onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import * as echarts from 'echarts'

const props = defineProps({
  option: { type: Object, required: true },
  height: { type: String, default: '100%' }
})

const host = ref(null)
const chart = shallowRef(null)
let observer = null

function render() {
  if (!chart.value) return
  chart.value.setOption(props.option, { notMerge: true, lazyUpdate: true })
}

function resize() {
  chart.value?.resize()
}

onMounted(() => {
  chart.value = echarts.init(host.value, null, { renderer: 'canvas' })
  render()
  observer = new ResizeObserver(() => resize())
  observer.observe(host.value)
})

watch(() => props.option, render, { deep: true })

onBeforeUnmount(() => {
  observer?.disconnect()
  chart.value?.dispose()
  chart.value = null
})

defineExpose({ resize })
</script>

<style scoped>
.base-chart {
  width: 100%;
  height: 100%;
  min-height: 0;
}
</style>
