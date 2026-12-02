<template><div class="base-stats"><button v-for="card in cards" :key="card.key" :class="{active:active===card.key}" @click="$emit('filter',card.key)"><span>{{ card.label }}<i :class="`fa ${card.icon}`" aria-hidden="true"></i></span><strong>{{ card.value }}</strong><small>{{ card.hint }}</small></button></div></template>
<script setup>
import {computed} from 'vue'
import {missingNode} from './node/model'
const props=defineProps({rows:Array,active:String,summary:Object});defineEmits(['filter'])
const cards=computed(()=>[{key:'all',label:'服务总数',value:props.summary?.total??props.rows.length,icon:'fa-services',hint:'查看全部服务'},{key:'checked',label:'已校核服务数',value:props.summary?.checked??props.rows.filter(r=>r.checkStatus==='已校核').length,icon:'fa-check-circle',hint:'筛选已校核'},{key:'pending',label:'待校核服务数',value:props.summary?.pending??props.rows.filter(r=>r.checkStatus==='待校核').length,icon:'fa-clock-o',hint:'筛选待校核'},{key:'missing',label:'节点归属缺失服务数',value:props.summary?.missing??props.rows.filter(missingNode).length,icon:'fa-exclamation-circle',hint:'未识别原始或校核后节点归属'},{key:'clusters',label:'涉及集群总数',value:props.summary?.clusters??new Set(props.rows.map(r=>r.clusterName)).size,icon:'fa-sitemap',hint:'按集群排序查看'}])
</script>
