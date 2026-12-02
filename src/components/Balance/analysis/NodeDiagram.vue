<template><div class="node-diagram"><AnalysisChart :option="option" /></div></template>
<script setup>
import {computed} from 'vue'
import AnalysisChart from './AnalysisChart.vue'
import {base,colors} from './chartOptions'
const props=defineProps({balanced:Boolean,nodes:{type:Array,default:()=>[50,40,45]}})
const option=computed(()=>{const o=base();o.xAxis.data=['A节点','B节点','C节点'];o.yAxis.name='CPU 利用率 (%)';o.yAxis.max=value=>Math.max(100,Math.ceil(value.max/10)*10);o.tooltip.valueFormatter=v=>`${Number(v).toFixed(2)}%`;o.series=[{name:props.balanced?'平衡参考':'选中时点利用率',type:'bar',barMaxWidth:38,label:{show:true,position:'top',formatter:'{c}%',color:'#b9d9ed'},data:(props.balanced?[50,50,50]:props.nodes).map((value,index)=>({value,itemStyle:{color:colors[index]}})),markLine:{symbol:'none',data:[{yAxis:100}],label:{formatter:'容量边界'},lineStyle:{color:'#eabf6b'}}}];return o})
</script>
<style scoped>.node-diagram{height:100%;min-height:0}</style>
