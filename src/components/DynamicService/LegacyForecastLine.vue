<template><div class="chart-card"><div class="toolbar"><select :value="area" aria-label="图表所属区域" @change="$emit('update:area',$event.target.value)"><option v-for="item in areas" :key="item">{{ item }}</option></select><select :value="cluster" aria-label="图表集群" @change="$emit('update:cluster',$event.target.value)"><option v-for="item in clusters" :key="item.name" :value="item.name">{{ item.name }}</option></select></div><DecisionChart :option="option" /></div></template>
<script setup>
import {computed} from 'vue';import DecisionChart from './decision/DecisionChart.vue';import {forecastOption} from './decision/chartOptions'
const props=defineProps({metric:Object,labels:Object,unit:String,nodeMode:String,area:String,cluster:String,areas:Array,clusters:Array});defineEmits(['update:area','update:cluster']);const option=computed(()=>forecastOption(props.metric,props.labels,props.unit,props.nodeMode))
</script>
<style scoped>.chart-card{height:100%;position:relative;padding-top:38px}.toolbar{position:absolute;top:0;right:0;display:flex;gap:6px}.toolbar select{max-width:180px;font-size:11px}</style>
