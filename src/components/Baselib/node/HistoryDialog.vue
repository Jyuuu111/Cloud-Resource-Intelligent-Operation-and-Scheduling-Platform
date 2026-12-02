<template><NodeDialog :title="`修改历史 · ${row.serviceId}`" width="1000px" @close="$emit('close')"><p class="base-muted">{{ row.serviceName }} · {{ row.clusterName }}。展示后端保存的仿真校核及修改记录。</p><div class="base-table-scroll base-preview"><table><thead><tr><th>操作时间</th><th>操作类型</th><th>操作人员</th><th>修改字段</th><th>修改前</th><th>修改后</th><th>备注</th></tr></thead><tbody><template v-for="(record,i) in [...row.history].reverse()" :key="i"><tr v-for="(change,j) in record.changes" :key="j"><td>{{ record.time }}</td><td>{{ record.type }}</td><td>{{ record.actor }}</td><td>{{ change.field }}</td><td>{{ display(change,change.before) }}</td><td>{{ display(change,change.after) }}</td><td>{{ record.remark || '—' }}</td></tr></template><tr v-if="!row.history.length"><td colspan="7" class="base-empty">暂无修改历史</td></tr></tbody></table></div><template #footer><button @click="$emit('close')">关闭</button></template></NodeDialog></template>
<script setup>
import NodeDialog from './NodeDialog.vue'
import {nodeLabel} from './model'
defineProps({row:Object});defineEmits(['close']);const display=(change,value)=>['originalNode','verifiedNode'].includes(change.key)&&value!=='—'?nodeLabel(value):value
</script>
