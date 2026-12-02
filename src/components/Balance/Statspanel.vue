<template>
  <div class="stats-alert-container">
    <div class="stats-center-section">
      <button
        v-for="(level,index) in levels"
        :key="level"
        class="stats-item"
        :class="{ 'is-selected': active === level }"
        :aria-pressed="active === level"
        :aria-label="`${labels[index]}服务 ${serviceCount(level)} 个服务`"
        :title="`当前查询范围：${labels[index]}服务 ${serviceCount(level)} 个服务；按所属${objectLabel}风险关联统计。点击筛选，再次点击取消`"
        @click="$emit('filter',level)"
      >
        <img :src="icons[index]" alt="" class="item-img">
        <div class="stats-content">
          <div class="stats-label">{{ labels[index] }}服务</div>
          <div class="stats-number">{{ serviceCount(level) }}<small>个服务</small></div>
        </div>
      </button>
    </div>
    <p class="stats-scope">当前查询范围内服务数 · 按所属{{ objectLabel }}风险关联统计，与动态服务采用相同服务档案。</p>
  </div>
</template>
<script setup>
import {computed} from 'vue'
import low from '@/assets/11.svg'
import medium from '@/assets/21.svg'
import high from '@/assets/22.svg'
import { levels } from './analysis/model'
const props = defineProps({ rows: { type: Array, default: () => [] }, active: String, services: {type:Array,default:()=>[]}, counts:Object, kind:{type:String,default:'cluster'} })
defineEmits(['filter'])
const objectLabel=computed(()=>props.kind==='pool'?'资源池':'集群')
const serviceCount=level=>{const ids=new Set(props.rows.filter(r=>r.risk===level).map(r=>r.id));if(props.counts)return [...ids].reduce((sum,id)=>sum+(props.counts[id]||0),0);return new Set(props.services.filter(u=>ids.has(props.kind==='pool'?u.poolId:u.clusterId)).map(u=>u.id)).size}
const icons = [low,medium,high]
const labels = ['低风险','中风险','高风险']
</script>
<style scoped>
.stats-alert-container { width:100%; flex-shrink:0; }
.stats-center-section { display:flex; align-items:center; justify-content:center; gap:64px; width:100%; }
button.stats-item { position:relative; width:210px; height:150px; min-width:150px; display:flex; align-items:center; justify-content:center; padding:0; border:0; border-radius:0; background:transparent; box-shadow:none; }
button.stats-item:hover { background:transparent; border:0; }
.item-img { position:absolute; bottom:0; left:0; width:100%; height:auto; object-fit:contain; pointer-events:none; }
.stats-content { position:absolute; inset:0; display:flex; flex-direction:column; align-items:center; justify-content:center; text-align:center; padding:0 8px 44px; pointer-events:none; }
.stats-label { font-size:20px; font-weight:bold; color:#00f7ff; text-shadow:0 0 10px rgba(0,247,255,.65); margin-bottom:6px; letter-spacing:2px; }
.stats-number small{font-size:14px;letter-spacing:0;margin-left:5px}.stats-scope{font-size:13px;color:#91acc9;text-align:center;margin:0 0 8px;line-height:1.6}.stats-number { font-size:30px; font-weight:bold; color:#fff; text-shadow:0 0 15px rgba(0,247,255,.8); letter-spacing:3px; line-height:1.3; }
.is-selected .stats-label { text-decoration:underline; text-underline-offset:6px; }
@media(max-width:800px) { .stats-center-section { gap:20px; } button.stats-item { width:180px; min-width:0; height:130px; } .stats-label { font-size:18px; } .stats-content { padding-bottom:36px; } }
@media(max-width:500px) { .stats-center-section { gap:10px; } button.stats-item { flex:1; height:110px; } .stats-label { font-size:16px; letter-spacing:1px; } .stats-number small{font-size:14px;letter-spacing:0;margin-left:5px}.stats-scope{font-size:13px;color:#91acc9;text-align:center;margin:0 0 8px;line-height:1.6}.stats-number { font-size:26px; } .stats-content { padding-bottom:26px; } }
</style>
