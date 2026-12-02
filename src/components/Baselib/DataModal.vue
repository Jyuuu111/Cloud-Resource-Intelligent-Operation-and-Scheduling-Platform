<template>
 <NodeDialog :title="titles[mode]" @close="$emit('close')">
  <p class="base-muted">后端仿真数据 · 原始节点归属与校核后节点归属独立保存</p>
  <form id="node-record-form" class="base-form" novalidate @submit.prevent="submit">
   <fieldset :disabled="mode === 'view'" class="base-form-grid">
    <label v-for="[key,label] in textFields" :key="key">{{ label }} *<input v-model.trim="form[key]" :aria-label="label" :disabled="mode === 'check'" :maxlength="key==='serviceId'?64:120" required></label>
    <label>部署类型 *<select v-model="form.placementMode" :disabled="mode === 'check'" @change="placementChanged"><option v-for="w in placementModes" :key="w">{{ w }}</option></select></label>
    <label>原始接入节点归属 *<select v-model="form.originalNode" :disabled="mode === 'check'"><option v-for="p in nodes" :key="p.value" :value="p.value" :disabled="!allowed(p.value)">{{ p.label }}</option></select></label>
    <label>校核后节点归属 *<select v-model="form.verifiedNode"><option v-for="p in nodes" :key="p.value" :value="p.value" :disabled="!allowed(p.value)">{{ p.label }}</option></select></label>
    <label>数据来源 *<input v-model.trim="form.source" maxlength="120" aria-label="数据来源" list="node-sources"><datalist id="node-sources"><option>运维核实</option><option>历史采集</option><option>人工录入</option></datalist></label>
    <label>校核状态 *<select v-model="form.checkStatus"><option v-for="s in statuses" :key="s">{{ s }}</option></select></label>
    <label v-if="mode !== 'view'">操作人员 *<input v-model.trim="actor" maxlength="50" aria-label="操作人员" required></label>
    <label class="base-wide">{{ mode === 'check' ? '校核说明 *' : '备注' }}<textarea v-model="form.notes" rows="3" maxlength="2000" :aria-label="mode === 'check' ? '校核说明' : '备注'"></textarea></label>
   </fieldset>
   <p v-if="form.originalNode !== form.verifiedNode" class="base-notice">节点归属差异：原始 {{ nodeLabel(form.originalNode) }} → 校核后 {{ nodeLabel(form.verifiedNode) }}，保存时不会覆盖原始节点归属。</p>
   <p v-if="form.placementMode !== '单节点'" class="base-muted">三节点部署不分配单一 A/B/C 节点；校核确认时请选择“不适用”。缺少识别信息保留“未识别”。</p>
   <p v-if="placementNotice" class="base-notice">{{ placementNotice }}</p>
   <ul v-if="errors.length" class="base-errors" role="alert"><li v-for="e in errors" :key="e">{{ e }}</li></ul><p v-if="saveError" class="base-errors" role="alert">{{ saveError }}</p>
  </form>
  <template #footer><button v-if="mode === 'view'" v-permission="'data:delete'" class="base-danger-button base-delete" type="button" @click="$emit('delete')">删除记录</button><button type="button" @click="$emit('close')">{{ mode === 'view' ? '关闭' : '取消' }}</button><button v-if="mode !== 'view'" class="base-primary" type="submit" form="node-record-form" :disabled="busy">{{ busy ? '保存中…' : mode === 'check' ? '提交校核' : '保存记录' }}</button></template>
 </NodeDialog>
</template>
<script setup>
import {reactive,ref} from 'vue'
import NodeDialog from './node/NodeDialog.vue'
import {blank,placementModes,nodes,statuses,nodeLabel,validateRecord} from './node/model'
const props=defineProps({row:Object,mode:String,records:Array,busy:Boolean,saveError:String})
const emit=defineEmits(['save','close','delete'])
const titles={add:'新增服务记录',edit:'编辑服务记录',view:'服务记录详情',check:'单条节点归属校核'}
const form=reactive({...blank(),...JSON.parse(JSON.stringify(props.row||{}))})
if(props.mode==='check')form.checkStatus='已校核'
const actor=ref('演示操作员'),errors=ref([]),placementNotice=ref('')
const textFields=[['serviceId','服务编号'],['serviceName','服务名称'],['region','所属区域'],['clusterName','集群名称']]
const allowed=value=>value==='UNKNOWN'||(form.placementMode==='单节点'?['A','B','C'].includes(value):value==='NA')
function placementChanged(){if(!allowed(form.verifiedNode))form.verifiedNode='UNKNOWN';if(form.checkStatus==='已校核')form.checkStatus='待校核';placementNotice.value='部署类型已变化，原始节点归属仍保留；不适用的校核结果已置为未识别，请确认节点归属，存在原始冲突时可标记校核异常。'}
function submit(){errors.value=validateRecord(form,props.records,props.row?.id);if(!actor.value)errors.value.push('请填写操作人员');if(props.mode==='check'&&!form.notes.trim())errors.value.push('请填写校核说明');if(!errors.value.length)emit('save',{...form},actor.value)}
</script>
