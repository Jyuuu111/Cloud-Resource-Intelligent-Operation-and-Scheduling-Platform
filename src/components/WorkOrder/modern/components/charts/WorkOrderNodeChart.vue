<template><BaseChart :option="option" /></template>
<script setup>
import { computed } from 'vue'
import BaseChart from './BaseChart.vue'
import { buildOption, categoryAxis, valueAxis, palette } from '../../config/chartTheme'
const props = defineProps({loads:{type:Array,default:()=>[]}})
const option=computed(()=>buildOption({legend:{show:false},grid:{top:26,right:12,left:2,bottom:0,containLabel:true},tooltip:{trigger:'axis',valueFormatter:value=>`${value} vCPU`},xAxis:categoryAxis({data:['A节点','B节点','C节点'],axisLabel:{color:palette.text2,fontSize:13}}),yAxis:valueAxis({axisLabel:{color:palette.text2,fontSize:12}}),series:[{type:'bar',barMaxWidth:42,label:{show:true,position:'top',color:palette.text1,fontSize:13},data:props.loads.map((value,index)=>({value,itemStyle:{color:[palette.danger,palette.blue,palette.ok][index],borderRadius:[3,3,0,0]}}))}]}))
</script>
