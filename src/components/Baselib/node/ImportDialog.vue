<template>
 <NodeDialog title="批量导入服务节点归属数据" width="1000px" @close="$emit('close')">
  <ol class="base-import-steps"><li v-for="(label,index) in ['下载模板','上传文件','预览与校验','确认导入 / 结果']" :key="label" :class="{active:step===index+1}">{{ index+1 }} {{ label }}</li></ol>
  <section v-if="step===1" class="base-import-start"><h4>下载标准模板</h4><p>支持 UTF-8 CSV（可在 Excel 中另存为 CSV UTF-8），最多 2 MB、5000 条记录。模板中示例仅用于演示。</p><button @click="template">下载 CSV 模板</button> <button @click="step=2">已有 CSV，直接上传</button></section><section v-if="step===2" class="base-import-start"><h4>选择本地 CSV 文件</h4><input type="file" accept=".csv,text/csv" :disabled="reading" aria-label="选择 CSV 文件" @change="readFile"><p>原始节点归属和校核后节点归属分列；未识别请填写“未识别”，三节点部署校核后节点归属可填写“不适用”。</p></section>
  <template v-if="step===3"><p class="base-preview-count">待导入 {{ preview.length }} 条 · 有效 {{ valid.length }} 条 · 异常 {{ preview.length-valid.length }} 条</p><p>仅导入有效记录，异常记录不会写入。已有服务编号不会被覆盖。</p><div class="base-table-scroll base-preview"><table><thead><tr><th>行号</th><th>服务编号</th><th>服务名称</th><th>集群</th><th>部署类型</th><th>原始节点归属</th><th>校核后节点归属</th><th>校验结果</th></tr></thead><tbody><tr v-for="item in preview" :key="item.line"><td>{{ item.line }}</td><td>{{ item.record.serviceId }}</td><td>{{ item.record.serviceName }}</td><td>{{ item.record.clusterName }}</td><td>{{ item.record.placementMode }}</td><td>{{ nodeLabel(item.record.originalNode) }}</td><td>{{ nodeLabel(item.record.verifiedNode) }}</td><td :class="item.errors.length?'base-errors':'base-success'">{{ item.errors.join('；') || '可导入' }}</td></tr></tbody></table></div><p v-if="preview.some(r=>r.errors.length)"><button @click="exportErrors">下载错误清单</button></p></template>
  <div v-if="step===4" class="base-import-result"><h4>导入完成</h4><p>成功 {{ result.success }} 条，失败 {{ result.failed }} 条。</p><p>记录及操作历史已保存至后端演示数据库。</p><button v-if="result.failed" @click="exportErrors">下载失败记录及原因</button></div>
  <p v-if="reading" role="status">正在读取并校验 CSV 文件…</p><p v-if="error || saveError" class="base-errors" role="alert">{{ error || saveError }}</p>
  <template #footer><button @click="$emit('close')">{{ step===4?'关闭':'取消' }}</button><button v-if="step===2" @click="step=1;error=''">返回下载模板</button><button v-if="step===3" @click="step=2;error=''">重新选择文件</button><button v-if="step===3" class="base-primary" :disabled="!valid.length||busy" @click="confirm">{{ busy ? '导入中…' : `确认导入 ${valid.length} 条有效记录` }}</button></template>
 </NodeDialog>
</template>
<script setup>
import {ref,computed} from 'vue'
import NodeDialog from './NodeDialog.vue'
import {blank,fields,downloadCsv,previewImport,nodeLabel} from './model'
const props=defineProps({records:Array,busy:Boolean,saveError:String});const emit=defineEmits(['close','import'])
const step=ref(1),preview=ref([]),error=ref(''),reading=ref(false),result=ref({success:0,failed:0})
const valid=computed(()=>preview.value.filter(r=>!r.errors.length))
function template(){downloadCsv('集群服务节点归属导入模板.csv',[{...blank(),serviceId:'IMPORT_DEMO_001',serviceName:'导入演示服务',region:props.records[0]?.region||'',clusterName:props.records[0]?.clusterName||'',originalNode:'A',verifiedNode:'UNKNOWN'}],fields.slice(0,9));step.value=2}
async function readFile(event){error.value='';const file=event.target.files[0];if(!file)return;reading.value=true;try{if(!/\.csv$/i.test(file.name))throw new Error('仅支持 CSV 文件，请另存为 CSV UTF-8 后导入');if(file.size>2*1024*1024)throw new Error('文件不能超过2 MB');const data=new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer());const items=previewImport(data,props.records);if(items.length>5000)throw new Error('单次最多导入5000条记录');preview.value=items;step.value=3}catch(e){error.value=e instanceof TypeError?'文件不是有效 UTF-8，请在 Excel 中另存为 CSV UTF-8':e.message}finally{reading.value=false;event.target.value=''}}
function confirm(){emit('import',valid.value.map(r=>r.record),success=>{result.value={success,failed:preview.value.length-success};step.value=4})}
function exportErrors(){downloadCsv('导入错误清单.csv',preview.value.filter(r=>r.errors.length).map(r=>({...r.record,line:r.line,error:r.errors.join('；')})),[['pool','文件行号'],...fields.slice(0,9),['error','失败原因']])}
</script>
