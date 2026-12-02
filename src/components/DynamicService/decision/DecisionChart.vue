<template><div ref="host" class="ds-chart-host"></div></template>
<script setup>
import {ref,onMounted,onBeforeUnmount,watch} from 'vue'
import * as echarts from 'echarts'
const props=defineProps({option:Object});const host=ref(null);let chart,observer
onMounted(()=>{chart=echarts.init(host.value);chart.setOption(props.option);observer=new ResizeObserver(()=>chart.resize());observer.observe(host.value)})
watch(()=>props.option,option=>chart?.setOption(option,{notMerge:true}),{deep:true});onBeforeUnmount(()=>{observer?.disconnect();chart?.dispose()})
</script>
<style scoped>.ds-chart-host{width:100%;height:100%;min-height:0}</style>
