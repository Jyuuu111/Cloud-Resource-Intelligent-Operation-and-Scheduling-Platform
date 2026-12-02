<template>
  <Teleport to="body">
    <div class="order-overlay" @keydown="onKeydown" @wheel.stop @touchmove.stop>
      <section ref="dialog" class="order-dialog" role="dialog" aria-modal="true" aria-labelledby="order-title" tabindex="-1">
        <header class="order-head"><div class="order-heading"><h2 id="order-title">工单详情</h2><span class="num">{{ order.id }}</span> <TechTag :text="`${order.businessType || order.type}工单`" /> <TechTag :text="order.status" :tone="step === 5 ? 'ok' : order.status === '已退回' || order.status === '已超时' ? 'danger' : 'blue'" /></div><button class="close-button" aria-label="关闭工单详情" :disabled="busy" @click="close">×</button></header>
        <div class="order-body">
          <ol class="order-steps"><li v-for="(label,i) in steps" :key="label" :class="{ done: i < step, active: i === step }"><span class="step-marker">{{ i < step || step === 5 ? '✓' : i+1 }}</span><strong>{{ label }}</strong><time>{{ stepTime(i) }}</time></li></ol>
          <p v-if="order.status === '已超时' || order.status === '已退回' || step < 0" class="notice">{{ order.status === '已超时' ? '工单已超时，当前仍处于运维处理阶段。' : order.status === '已退回' ? '工单已退回，请查看处理记录中的原因并修改反馈。' : '暂未识别的流程状态，请核实业务记录。' }}</p>
          <div class="detail-columns">
            <section class="detail-card basic-card"><h3>基本信息</h3><dl class="info-grid"><div v-for="[label,value] in basicInfo" :key="label"><dt>{{ label }}</dt><dd><TechTag v-if="label === '推荐接入节点归属'" :text="value" :dot="false" tone="blue" /><template v-else>{{ value ?? '暂无数据' }}</template></dd></div></dl></section>
            <section class="detail-card recommendation-card"><div class="card-title"><h3>推荐分析</h3><TechButton size="sm" @click="tab = '集群资源负载情况'">查看资源负载详情</TechButton></div><div class="recommendation-layout"><div class="recommendation-plot"><h4>集群三节点资源负载分布（当前）</h4><span class="chart-unit">资源负载（vCPU）</span><div v-if="order.loads?.length" class="load-chart"><WorkOrderNodeChart :loads="order.loads" /></div><p v-else class="empty">暂无集群三节点资源负载数据</p></div><div class="recommendation-result"><h4>推荐结果</h4><p class="recommended-node">推荐接入节点归属 <TechTag :text="node(order.recommendation?.node, '待推荐')" tone="blue" :dot="false" /></p><h4>推荐原因</h4><p>{{ order.recommendation?.reason || '暂无推荐分析结果，等待业务数据。' }}</p><p>预计新增资源负载：{{ order.estimatedLoad != null ? `${order.estimatedLoad} vCPU` : '暂无数据' }}</p><p v-if="order.recommendation?.predicted">演示估算接入后：{{ order.recommendation.predicted.join(' / ') }} vCPU（A / B / C）</p></div></div></section>
          </div>
          <nav class="order-tabs" role="tablist" aria-label="工单详情内容"><button v-for="(label,i) in tabs" :id="`order-tab-${i}`" :key="label" role="tab" :aria-selected="tab === label" :tabindex="tab === label ? 0 : -1" aria-controls="order-tab-panel" :class="{ active: tab === label }" @click="tab = label" @keydown="switchTab($event,i)">{{ label }}</button></nav>
          <section id="order-tab-panel" role="tabpanel" :aria-labelledby="`order-tab-${tabs.indexOf(tab)}`">
            <WorkOrderFeedback v-if="tab === '运维反馈'" :form="form" @update:form="Object.assign(form, $event)" :editable="editable" :busy="busy" :address="order.address" :location="order.location" />
            <ol v-else-if="tab === '处理记录'" class="timeline"><li v-for="(record,i) in order.records || []" :key="i"><time>{{ record.time }}</time><strong>{{ record.actor }}</strong><p>{{ record.content }} · {{ record.result }}</p></li><li v-if="!order.records?.length" class="empty">暂无处理记录</li></ol>
            <div v-else-if="tab === '关联告警'"><div v-for="alarm in order.alarms || []" :key="alarm.id" class="detail-card">{{ alarm.id }} · {{ alarm.type }} · {{ alarm.cluster || order.cluster }} · {{ alarm.metric }} · {{ alarm.status }}</div><p v-if="!order.alarms?.length" class="empty">暂无关联告警</p></div>
            <dl v-else-if="tab === '服务画像'" class="info-grid detail-card"><div v-for="[label,key] in [['资源负载类型','loadType'],['实际资源负载（vCPU）','load'],['是否纳管','controlled'],['是否可调','adjustable']]" :key="key"><dt>{{ label }}</dt><dd>{{ order.feedback?.[key] ?? order.userProfile?.[key] ?? '暂无数据' }}</dd></div></dl>
            <div v-else-if="tab === '集群资源负载情况'" class="detail-card"><div v-if="order.loads?.length" class="load-chart"><BarColumns :categories="['A 节点','B 节点','C 节点']" :series="[{name:'当前资源负载',data:order.loads}]" unit="vCPU" /></div><p v-else class="empty">暂无集群资源负载数据</p><p>负载率：{{ order.loadRates?.map(v => `${v}%`).join(' / ') || '暂无数据' }}</p></div>
            <div v-else class="detail-card"><p v-if="!form.attachments.length" class="empty">暂无附件资料</p><p v-for="(file,i) in form.attachments" :key="i"><a :href="file.data" :download="file.name">{{ file.name }}</a> · {{ file.type || '未知类型' }} · 后端演示资料</p></div>
          </section>
        </div>
        <footer class="order-footer">
          <p role="status" :class="{ notice: failed }">{{ message || '后端仿真数据 · 修改保存到服务器演示数据库' }}</p>
          <div v-if="actions.includes('assign')" class="action-input"><label>负责人 <select v-model="worker" :disabled="busy"><option value="">请选择</option><option v-for="w in workers" :key="w.id">{{ w.name }}</option></select></label></div>
          <input v-if="actions.includes('return')" v-model="returnReason" aria-label="退回原因" placeholder="退回修改时请填写原因" maxlength="500" :disabled="busy">
          <TechButton :disabled="busy" @click="close">关闭</TechButton>
          <TechButton v-if="editable" :loading="busy" @click="act('save')">保存草稿</TechButton>
          <TechButton v-for="action in actions" :key="action" :loading="busy"  :variant="action === 'return' ? 'danger' : 'primary'" @click="act(action)">{{ actionLabels[action] }}</TechButton>
        </footer>
      </section>
    </div>
  </Teleport>
</template>
<script setup>
import { computed, nextTick, onMounted, onBeforeUnmount, reactive, ref } from 'vue'
import TechTag from './ui/TechTag.vue'
import TechButton from './ui/TechButton.vue'
import BarColumns from './charts/BarColumns.vue'
import WorkOrderNodeChart from './charts/WorkOrderNodeChart.vue'
import WorkOrderFeedback from './WorkOrderFeedback.vue'
import {useAuthStore} from '@/stores/auth'
import { steps, stepIndex, actionsFor, persistLocal } from '../composables/workorderModel'
const props = defineProps({ order: { type: Object, required: true }, workers: { type: Array, default: () => [] } })
const emit = defineEmits(['close', 'updated'])
const dialog = ref(null), tab = ref('运维反馈'), busy = ref(false), message = ref(''), failed = ref(false), worker = ref(''), returnReason = ref('')
const tabs = ['运维反馈','处理记录','关联告警','服务画像','集群资源负载情况','附件资料']
const actionLabels = { assign:'分配工单', start:'开始实施', feedback:'提交运维反馈', approve:'审核通过并完成', return:'退回修改' }
const form = reactive({ node:'', artifactState:'', loadType:'', load:'', controlled:'', adjustable:'', worker:'', time:'', notes:'', result:'', reason:'', attachments:JSON.parse(JSON.stringify(props.order.attachments || [])), ...JSON.parse(JSON.stringify(props.order.feedback || {})) })
if(form.time)form.time=form.time.replace(' ','T').slice(0,16)
const step = computed(() => stepIndex(props.order.status))
const auth=useAuthStore()
const actions = computed(() => actionsFor(props.order.status).filter(a=>auth.can(a==='assign'?'workorder:assign':['approve','return'].includes(a)?'workorder:approve':'workorder:feedback')))
const editable = computed(() => actions.value.includes('feedback'))
const node = (p, empty = '暂无数据') => p ? `${p} 相` : empty
const basicInfo = computed(() => [['工单编号',props.order.id],['外部工单编号',props.order.externalId || '—'],['录入来源',({'manual':'手工录入','file-import':'文件导入'}[props.order.source]) || '业务流程生成'],['处理期限',props.order.deadline],['工单说明',props.order.notes || '—'],['工单类型',props.order.businessType || props.order.type],['服务编号',props.order.serviceId],['服务名称',props.order.serviceName],['所属集群',props.order.cluster],['服务地址',props.order.address],['部署类型',props.order.placement],['原接入节点归属',node(props.order.originalNode)],['推荐接入节点归属',node(props.order.recommendation?.node,'待推荐')],['资源负载预估',props.order.estimatedLoad != null ? `${props.order.estimatedLoad} vCPU` : null],['实际接入节点归属',node(props.order.actualNode,'待反馈')],['创建时间',props.order.createdAt],['负责人',props.order.worker || '待分配'],['治理类型',props.order.type]])
function stepTime(index) {
  if(index > step.value) return ''
  if(index === 0) return props.order.createdAt || ''
  const labels = {1:['分配工单'],2:['开始实施'],4:['提交运维反馈'],5:['审核通过并完成工单','提交反馈并按策略完成']}
  return [...(props.order.records || [])].reverse().find(record => labels[index]?.includes(record.content))?.time || ''
}

async function act(action) {
  busy.value = true; failed.value = false; message.value = ''
  try {
    const updated = await persistLocal(props.order,action,{ feedback: ['save','feedback'].includes(action) ? JSON.parse(JSON.stringify(form)) : undefined, worker:worker.value, reason:returnReason.value })
    emit('updated',updated); message.value = action === 'save' ? '草稿已保存到后端数据库' : '操作成功，后端工单状态已更新'
  } catch(error) { failed.value = true; message.value = error.name === 'QuotaExceededError' ? '浏览器存储空间不足，请移除部分附件后重试' : error.message; if(action === 'feedback') tab.value = '运维反馈' }
  finally { busy.value = false }
}
function close() { if(!busy.value) emit('close') }
function switchTab(event,i) { if(['ArrowLeft','ArrowRight','Home','End'].includes(event.key)) { event.preventDefault(); const index = event.key === 'Home' ? 0 : event.key === 'End' ? tabs.length-1 : (i + (event.key === 'ArrowRight' ? 1 : tabs.length-1)) % tabs.length; tab.value = tabs[index]; nextTick(() => dialog.value.querySelector(`#order-tab-${index}`).focus()) } }
function onKeydown(event) {
  if(event.key === 'Escape') { event.preventDefault(); close() }
  if(event.key === 'Tab') { const nodes = [...dialog.value.querySelectorAll('button:not(:disabled),input:not(:disabled),select:not(:disabled),textarea:not(:disabled),a[href]')].filter(n => n.getClientRects().length && !n.closest('fieldset:disabled') && n.tabIndex >= 0); const first = nodes[0], last = nodes.at(-1); if(event.shiftKey && (document.activeElement === first || document.activeElement === dialog.value)) { event.preventDefault(); last?.focus() } else if(!event.shiftKey && document.activeElement === last) { event.preventDefault(); first?.focus() } }
}
let priorFocus, priorOverflow
onMounted(() => { priorFocus = document.activeElement; priorOverflow = document.body.style.overflow; document.body.style.overflow = 'hidden'; dialog.value.focus() })
onBeforeUnmount(() => { document.body.style.overflow = priorOverflow; priorFocus?.focus({preventScroll:true}) })
</script>
<style src="./workorder-detail.css"></style>
