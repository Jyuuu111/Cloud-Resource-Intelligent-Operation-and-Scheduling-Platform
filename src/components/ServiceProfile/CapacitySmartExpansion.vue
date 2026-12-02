<template>
 <section class="quota-panel"><header><div><h3>服务资源配额试算</h3><p>基于合成 CPU 采样和目标利用率计算参考配额</p></div><span>vCPU / 合成数据</span></header>
  <div class="quota-form"><label>搜索服务<input v-model="search" placeholder="编号或名称，最多显示50项"></label><label>业务服务<select v-model="selected"><option v-for="service in services" :key="service.id" :value="service.id">{{service.serviceName}} · {{service.serviceId}}</option></select></label><label>试算场景<select v-model="scenario"><option value="new">新服务部署</option><option value="expansion">存量服务扩容</option></select></label><label>新增 CPU 需求<input v-model="input.load" type="number" min=".01" step="any"></label><label>现有配额（可选）<input v-model="input.currentCapacity" type="number" min=".01" step="any"></label><label>目标利用率<input v-model="input.targetRate" type="number" min=".5" max="1" step=".05"></label><button :disabled="busy||!selected" @click="run">{{busy?'计算中…':'计算参考配额'}}</button></div>
  <p v-if="error" role="alert" class="quota-error">{{error}}</p>
  <div v-if="result" class="quota-result"><div><small>历史峰值</small><strong>{{result.observedPeak.toFixed(2)}} <small>vCPU</small></strong></div><div><small>需求容量</small><strong>{{result.requiredCapacity}} <small>vCPU</small></strong></div><div><small>参考配额档位</small><strong>{{result.recommendedCapacity??'需人工设计'}} <small>vCPU</small></strong></div><p>{{result.basis}}。{{result.decision}}；该试算不会修改服务配额。</p></div>
 </section>
</template>
<script setup>
import {ref,watch,onBeforeUnmount} from 'vue'
import {backend,api} from '@/services/platform'
import {capacityTrial} from './portrait/capacityTrial'
const services=ref(backend.pages.profile?.records||[]),search=ref('')
const selected=ref(services.value[0]?.id||''),scenario=ref('expansion'),input=ref({load:2,currentCapacity:'',targetRate:.8}),result=ref(null),error=ref(''),busy=ref(false)
async function run(){busy.value=true;error.value='';result.value=null;try{const start=backend.meta.asOf,end=new Date(start+'T00:00:00');end.setDate(end.getDate()+1);const data=await api('/v2/telemetry?'+new URLSearchParams({serviceId:selected.value,start,end:end.toLocaleString('sv-SE').slice(0,10),bucketMinutes:60,view:'profile'}));if(data.items.length!==24||data.items.some(r=>r.samples!==4))throw new Error('所选日期采样不完整，无法试算');result.value=capacityTrial({cpuSeries:data.items.map(r=>r.cpuUsed)},scenario.value,input.value)}catch(e){error.value=e.message}finally{busy.value=false}}
let timer
watch(search,()=>{clearTimeout(timer);timer=setTimeout(async()=>{try{const data=await api('/v2/options/profile?'+new URLSearchParams({search:search.value}));services.value=data.items;if(!services.value.some(s=>s.id===selected.value))selected.value=services.value[0]?.id||''}catch(e){error.value=e.message}},150)},{immediate:true})
onBeforeUnmount(()=>clearTimeout(timer))
</script>
<style scoped>
.quota-panel{margin:16px;padding:20px;border:1px solid #357b9e77;border-radius:8px;background:#102540;color:#b3cde3}.quota-panel header{display:flex;justify-content:space-between;align-items:center}.quota-panel h3{color:#6ce2f1;margin:0;font-size:18px}.quota-panel header p{font-size:12px}.quota-panel header>span{font-size:11px;color:#6cb4ce}.quota-form{display:flex;flex-wrap:wrap;gap:14px;align-items:flex-end}.quota-form label{display:flex;flex:1;min-width:135px;flex-direction:column;gap:7px;font-size:12px}.quota-form input,.quota-form select{background:#0b1e35;color:#c6e0ef;border:1px solid #32617f;border-radius:4px;padding:9px;width:100%;box-sizing:border-box}.quota-form button{padding:10px 16px;background:#177da0;border:0;border-radius:4px;color:white;cursor:pointer}.quota-result{display:flex;flex-wrap:wrap;gap:18px;margin-top:18px;border-top:1px solid #35698555;padding-top:18px}.quota-result>div{flex:1}.quota-result strong{display:block;font-size:25px;color:#72e0e7;margin-top:5px}.quota-result small{font-size:11px}.quota-result p{width:100%;font-size:12px}.quota-error{color:#ffb1b1}
</style>
<style scoped>
.quota-panel{margin:0;padding:12px;height:100%;min-height:0;overflow:auto;box-sizing:border-box}
.quota-panel header{gap:8px;align-items:flex-start}.quota-panel h3{font-size:15px;margin:0}.quota-panel header p{font-size:10px;margin:4px 0}.quota-panel header>span{font-size:10px;max-width:62px}
.quota-form{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin-top:8px}.quota-form label{min-width:0;gap:4px;font-size:11px}.quota-form input,.quota-form select{height:30px;padding:4px 6px}.quota-form button{grid-column:1/-1;height:32px;padding:5px 10px}
.quota-result{gap:10px}.quota-result strong{font-size:19px}
</style>
