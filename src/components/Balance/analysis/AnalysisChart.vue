<template><div ref="host" class="latency_a_ms-chart-host"></div></template>
<script setup>
import {ref,onMounted,onBeforeUnmount,watch} from 'vue'
import * as echarts from 'echarts'
const props=defineProps({option:Object});const emit=defineEmits(['select']);const host=ref(null);let chart,observer
onMounted(()=>{chart=echarts.init(host.value);chart.setOption(props.option);chart.on('click',event=>emit('select',event));observer=new ResizeObserver(()=>chart.resize());observer.observe(host.value)})
watch(()=>props.option,option=>chart?.setOption(option,{notMerge:true}),{deep:true})
onBeforeUnmount(()=>{observer?.disconnect();chart?.dispose()})
</script>
<style scoped>.latency_a_ms-chart-host{height:100%;width:100%;min-height:0}</style>
