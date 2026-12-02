<template>
  <form class="feedback-layout" @submit.prevent>
    <fieldset :disabled="!editable || busy" class="feedback-card">
      <legend>运维实施反馈</legend>
      <div class="form-grid">
        <label><span>实际接入节点归属 <b>*</b></span><select v-model="form.node"><option value="">请选择</option><option v-for="p in ['A','B','C','ABC']" :key="p" :value="p">{{ p }}节点</option></select></label>
        <label><span>部署工件状态 <b>*</b></span><select v-model="form.artifactState"><option value="">请选择</option><option>已安装</option><option>沿用现有工件</option><option>待安装</option></select></label>
        <label><span>服务负载类型 <b>*</b></span><select v-model="form.loadType"><option value="">请选择</option><option>关键服务</option><option>弹性任务</option><option>常规服务</option></select></label>
        <label><span>实际资源负载大小 <b>*</b><small>（vCPU）</small></span><input v-model="form.load" type="number" min="0.001" max="100000" step="any" aria-label="实际资源负载大小"></label>
        <div v-for="item in [['controlled','是否纳管'],['adjustable','是否可调']]" :key="item[0]" class="radio-field" role="group" :aria-label="item[1]"><span>{{ item[1] }} <b>*</b></span><div><label v-for="value in ['是','否']" :key="value"><input v-model="form[item[0]]" type="radio" :name="item[0]" :value="value">{{ value }}</label></div></div>
        <label><span>实施人员 <b>*</b></span><input v-model="form.worker" maxlength="50" aria-label="实施人员"></label>
        <label><span>反馈时间 <b>*</b></span><input v-model="form.time" type="datetime-local" aria-label="反馈时间"></label>
        <label><span>实施结果 <b>*</b></span><select v-model="form.result"><option value="">请选择</option><option>正常</option><option>实施完成</option><option>异常</option></select></label>
        <label><span>异常原因 <b v-if="form.result === '异常'">*</b></span><input v-model="form.reason" maxlength="500" :required="form.result === '异常'" :placeholder="form.result === '异常' ? '请填写异常原因' : '发生异常时填写'"></label>
        <label class="wide notes-field"><span>运维备注</span><div><textarea v-model="form.notes" rows="3" maxlength="2000" placeholder="请填写运维实施及运行情况"></textarea><small class="notes-count">{{ form.notes.length }}/2000</small></div></label>
      </div>
    </fieldset>
    <aside class="detail-card site-card">
      <h4>运维照片</h4>
      <div class="photos">
        <div v-for="(file,i) in form.attachments" :key="i" class="photo-tile"><img v-if="file.type?.startsWith('image/')" :src="file.data" :alt="file.name"><span v-else class="file-icon">▤</span><a :href="file.data" :download="file.name" :title="file.name">{{ file.name }}</a><button v-if="editable" class="remove-photo" type="button" :disabled="busy" :aria-label="`移除 ${file.name}`" @click="form.attachments.splice(i,1)">×</button></div>
        <label v-if="editable" class="upload-tile"><input type="file" multiple accept="image/*,.pdf" :disabled="busy || reading" @change="addFiles"><span>＋</span><strong>{{ reading ? '读取中…' : '添加运维资料' }}</strong><small>照片 / 附件</small></label>
        <p v-else-if="!form.attachments.length" class="empty">暂无运维照片</p>
      </div>
      <p v-if="fileError" role="alert" class="notice">{{ fileError }}</p>
      <p class="attachment-note">点击保存或提交后写入后端 · 单文件 ≤ 2 MB，总计 ≤ 6 MB</p>
      <h4 class="location-title">定位信息</h4>
      <div class="location-layout"><div class="location-placeholder"><span>⌖</span><small>{{ location || '暂无运维定位' }}</small></div><div class="location-info"><dl><dt>定位</dt><dd>{{ location || '待补充' }}</dd><dt>地址</dt><dd>{{ address || '暂无地址信息' }}</dd></dl><span class="location-empty">{{ location ? '以运维记录为准' : '尚未采集坐标，暂无法定位到地图' }}</span></div></div>
    </aside>
  </form>
</template>
<script setup>
import { ref, reactive, watch } from 'vue'
const props = defineProps({ form: Object, editable: Boolean, busy: Boolean, address: String, location: String })
const emit = defineEmits(['update:form'])
const form = reactive(JSON.parse(JSON.stringify(props.form)))
watch(form, value => emit('update:form', JSON.parse(JSON.stringify(value))), {deep:true, flush:'sync'})
const fileError = ref(''), reading = ref(false)
async function addFiles(event) {
  fileError.value = ''; reading.value = true
  try {
    for (const file of event.target.files) {
      if(form.attachments.length>=9){fileError.value='最多添加9份附件';break}
      if (file.size > 2 * 1024 * 1024 || form.attachments.reduce((s,f) => s + (f.size || 0), 0) + file.size > 6 * 1024 * 1024) { fileError.value = '文件超出大小限制'; continue }
      if (!file.type.startsWith('image/') && !/\.pdf$/i.test(file.name)) { fileError.value = '不支持的文件类型'; continue }
      try {
        const data = await new Promise((resolve,reject) => { const reader = new FileReader(); reader.onload = () => resolve(reader.result); reader.onerror = reject; reader.readAsDataURL(file) })
        form.attachments.push({ name: file.name, type: file.type, size: file.size, data })
      } catch { fileError.value = '文件读取失败，请重试' }
    }
  } finally { event.target.value = ''; reading.value = false }
}
</script>
