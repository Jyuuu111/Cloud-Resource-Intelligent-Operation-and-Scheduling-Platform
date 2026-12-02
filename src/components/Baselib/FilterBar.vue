<template><form class="base-panel base-filters" @submit.prevent="$emit('query',{...form})"><h3>查询筛选</h3><div class="base-filter-grid"><label v-for="[key,label] in texts" :key="key">{{ label }}<input v-model.trim="form[key]" :aria-label="label" :placeholder="`请输入${label}`"></label><label>部署类型<select v-model="form.placementMode" aria-label="部署类型"><option value="">全部</option><option v-for="w in placementModes" :key="w">{{ w }}</option></select></label><label v-for="[key,label] in [['originalNode','原始接入节点归属'],['verifiedNode','校核后节点归属']]" :key="key">{{ label }}<select v-model="form[key]" :aria-label="label"><option value="">全部</option><option v-for="p in nodes" :key="p.value" :value="p.value">{{ p.label }}</option></select></label><label>校核状态<select v-model="form.checkStatus" aria-label="校核状态"><option value="">全部</option><option v-for="s in statuses" :key="s">{{ s }}</option></select></label><label>更新日期<input v-model="form.updatedDate" type="date" aria-label="更新日期"></label><div class="base-filter-actions"><button class="base-primary" type="submit">查询</button><button type="button" @click="$emit('reset')">重置</button></div></div></form></template>
<script setup>
import {reactive,watch} from 'vue'
import {placementModes,nodes,statuses} from './node/model'
const props=defineProps({value:Object});defineEmits(['query','reset'])
const form=reactive({...props.value});watch(()=>props.value,value=>Object.assign(form,value),{deep:true})
const texts=[['clusterName','集群名称'],['serviceId','服务编号'],['serviceName','服务名称'],['region','所属区域']]
</script>
