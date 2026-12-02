<template><PortraitDialog title="集群整体服务资源负载特征清单" @close="$emit('close')"><p class="pp-muted">继承主页面筛选，统计覆盖全部匹配服务，列表由服务器分页返回。</p><label>清单所属集群<select v-model="cluster" aria-label="清单所属集群"><option value="">当前筛选中的全部集群</option><option v-for="s in clusters" :key="s">{{s}}</option></select></label><div class="pp-classifications"><div v-for="s in loadSummary" :key="s.name">{{s.name}} {{s.count}} 个服务 · {{s.percent}}%</div></div><p>当前清单 {{total}} 条</p><PortraitTable :rows="rows" full/><div class="pp-paging"><button :disabled="page===1" @click="page--">上一页</button><span>{{page}}/{{pages}}</span><button :disabled="page>=pages" @click="page++">下一页</button></div><p v-if="error" class="pp-error" role="alert">{{error}}</p><template #footer><button @click="$emit('close')">关闭</button><button v-permission="'profile:export'" class="pp-primary" :disabled="!total" @click="download">导出当前清单（{{total}} 条）</button></template></PortraitDialog></template>
<script setup>
import {api,exportPlatform,backend} from '@/services/platform'
import {ref,computed,watch} from 'vue'
import PortraitDialog from './PortraitDialog.vue'
import PortraitTable from './PortraitTable.vue'
const props=defineProps({filters:{type:Object,default:()=>({})}});defineEmits(['close'])
const cluster=ref(''),page=ref(1),error=ref(''),rows=ref([]),total=ref(0),loadSummary=ref([])
const clusters=computed(()=>(backend.pages.profile?.clusters||[]).map(s=>s.name)),pages=computed(()=>Math.max(1,Math.ceil(total.value/10))),query=computed(()=>({...props.filters,...(cluster.value?{cluster:cluster.value}:{})}))
watch(cluster,()=>page.value=1)
watch([page,query],async(_,__,cleanup)=>{const controller=new AbortController();cleanup(()=>controller.abort());try{const data=await api('/v2/views/profile?'+new URLSearchParams({page:page.value,limit:10,filters:JSON.stringify(query.value)}),undefined,{signal:controller.signal});const p=data.pages.profile;rows.value=p.records;total.value=p.total;loadSummary.value=p.loadSummary;page.value=p.paging.page;error.value=''}catch(e){if(e.name!=='AbortError')error.value=e.message}},{immediate:true,deep:true})
async function download(){try{await exportPlatform('profile',rows.value,'集群服务画像清单.csv',{filters:query.value})}catch(e){error.value=e.message}}
</script>
