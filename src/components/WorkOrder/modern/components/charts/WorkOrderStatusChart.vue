<template>
  <div class="order-status-chart">
    <div class="order-status-chart__ring"><BaseChart :option="option" /></div>
    <ul class="order-status-chart__legend" aria-label="工单状态数量及占比">
      <li v-for="(item,index) in items" :key="item.name">
        <span class="legend-dot" :style="{background:color(item,index)}"></span>
        <span class="legend-name">{{ item.name === '待派单' ? '待分配' : item.name }}</span>
        <strong>{{ item.value }}</strong><span class="legend-percent">{{ percent(item.value) }}%</span>
      </li>
    </ul>
  </div>
</template>
<script setup>
import { computed } from 'vue'
import BaseChart from './BaseChart.vue'
import { palette, seriesColors, buildOption } from '../../config/chartTheme'
const props=defineProps({items:{type:Array,default:()=>[]}})
const total=computed(()=>props.items.reduce((sum,item)=>sum+item.value,0))
const color=(item,index)=>item.color || ({待派单:palette.warn,已分配:palette.info,处理中:palette.blue,已超时:palette.danger,已退回:palette.danger,已闭环:palette.ok,已完成:palette.ok,待审核:palette.blueSoft,待反馈:palette.cyanDeep})[item.name] || seriesColors[index%seriesColors.length]
const percent=value=>total.value ? (value/total.value*100).toFixed(1) : '0.0'
const option=computed(()=>buildOption({
 legend:{show:false},
 tooltip:{trigger:'item',formatter:params=>`${params.marker}${params.name === '待派单' ? '待分配' : params.name}：${params.value} 单（${percent(params.value)}%）`},
 graphic:[{type:'text',left:'center',top:'33%',style:{text:String(total.value),fill:palette.text1,font:'bold 32px "Microsoft YaHei", sans-serif',align:'center'}},{type:'text',left:'center',top:'57%',style:{text:'工单总数',fill:palette.text2,font:'14px "Microsoft YaHei", sans-serif',align:'center'}}],
 series:[{type:'pie',radius:['60%','88%'],center:['50%','50%'],label:{show:false},labelLine:{show:false},padAngle:2,itemStyle:{borderRadius:4},emphasis:{scaleSize:3},data:props.items.map((item,index)=>({name:item.name,value:item.value,itemStyle:{color:color(item,index)}}))}]
}))
</script>
<style scoped>
.order-status-chart{display:flex;align-items:center;gap:12px;height:100%;min-height:0}.order-status-chart__ring{flex:1 1 54%;height:100%;min-width:0}.order-status-chart__legend{flex:1 1 46%;display:flex;flex-direction:column;justify-content:center;gap:14px;padding:0 8px 0 0;margin:0;list-style:none;max-height:100%;overflow:auto}.order-status-chart__legend li{display:grid;grid-template-columns:9px minmax(70px,1fr) 28px 54px;align-items:center;gap:7px;font-size:14px;line-height:1.5}.legend-dot{width:9px;height:9px;border-radius:3px}.legend-name{color:var(--t-2);white-space:nowrap}.order-status-chart__legend strong{color:var(--t-1);font-size:16px;text-align:right}.legend-percent{color:var(--t-2);text-align:right;font-size:13px}
@media(max-width:1300px) and (min-width:751px){.order-status-chart{gap:4px}.order-status-chart__legend{padding-right:0}.order-status-chart__legend li{grid-template-columns:8px minmax(58px,1fr) 24px;gap:5px}.legend-percent{display:none}}
</style>
