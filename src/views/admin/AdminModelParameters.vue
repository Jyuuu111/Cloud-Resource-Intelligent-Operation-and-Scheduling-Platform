<template>
  <section class="model-page"><p v-if="error" class="admin-model-error" role="alert">{{ error }}</p><p v-if="!models.length&&!error">正在加载模型配置…</p><template v-if="models.length">

    <section class="model-console">
      <div class="console-head">
        <div>
          <span class="section-eyebrow">MODEL REGISTRY</span><h3>模型选择</h3>
          <p>当前模型配置：{{ activeModel.name }}。切换卡片后可先调整参数，再保存并确认切换当前预测配置。</p>
        </div>
        <span class="status-tag success">当前配置 · {{ activeModel.name }}</span>
      </div>

      <div class="model-cards">
        <article
          v-for="model in models"
          :key="model.code" role="button" tabindex="0" @keydown.enter="selectedCode=model.code" :aria-pressed="selectedCode===model.code"
          :class="['model-card', { active: selectedCode === model.code, enabled: model.enabled }]"
          @click="selectedCode = model.code"
        >
          <div class="card-head">
            <div>
              <h4>{{ model.name }}</h4>
              <p>{{ model.summary }}</p>
            </div>
            <span :class="['status-tag', model.enabled ? 'success' : 'warning']">
              {{ model.enabled ? '当前配置' : '候选模型' }}
            </span>
          </div>
          <div class="model-meta"><span>训练 / 推理服务：未接入</span><span>{{ predictionResults.some(r=>r.model.startsWith(model.code)) ? '已有基线评估' : '暂无评估结果' }}</span></div><p class="model-desc">{{ model.description }}</p>
          <div class="model-meta">
            <span>历史窗口 {{ model.params.seqLen }} 点</span>
            <span>预测 {{ model.params.predLen }} 点</span>
            <span>{{ model.params.stepMinutes }} 分钟粒度</span>
          </div>
        </article>
      </div>

      <section class="config-panel">
        <div class="panel-title">
          <div>
            <h3>{{ selectedModel.name }} 参数配置</h3>
            <p>{{ selectedModel.enabled ? '当前模型配置关联动态服务；执行的是下方明确标识的同期基线适配器。' : '当前正在编辑候选模型，保存后可显式切换为当前演示预测配置。' }}</p>
          </div>
          <button
            type="button"
            :class="selectedModel.enabled ? 'ghost' : ''"
            :disabled="busy||!auth.can('model:edit')" @click="activateSelectedModel"
          >
            {{ selectedModel.enabled ? '保持当前模型' : '设为当前模型' }}
          </button>
        </div>

        <div class="parameter-board">
          <div class="parameter-group">
            <div class="group-title">
              <h4>预测窗口</h4>
              <span>控制前台展示的预测范围</span>
            </div>
            <div class="form-grid">
              <label>
                <span>输入历史窗口 seq_len</span>
                <select v-model="selectedModel.params.seqLen">
                  <option value="24">24 点</option>
                  <option value="48">48 点</option>
                  <option value="96">96 点</option>
                </select>
                <small>默认 96 点；可选 24/48/96 点，当前间隔为 60 分钟。</small>
              </label>

              <label>
                <span>预测长度 pred_len</span>
                <select v-model="selectedModel.params.predLen">
                  <option value="4">未来 4 点</option>
                  <option value="8">未来 8 点</option>
                  <option value="12">未来 12 点</option>
                  <option value="24">未来 24 点</option>
                </select>
                <small>默认 4 点；可选 4/8/12/24 点，对应未来小时数。</small>
              </label>

              <label>
                <span>采样间隔</span>
                <select v-model="selectedModel.params.stepMinutes">
                  <option value="15" disabled>15 分钟（适配器未支持）</option>
                  <option value="30" disabled>30 分钟（适配器未支持）</option>
                  <option value="60">60 分钟</option>
                </select>
                <small>用于换算未来预测时长。</small>
              </label>
            </div>
          </div>

          <div class="parameter-group">
            <div class="group-title">
              <h4>结果处理</h4>
              <span>控制预测结果稳定性和复核阈值</span>
            </div>
            <div class="form-grid">
              <label>
                <span>归一化 use_norm</span>
                <select v-model="selectedModel.params.useNorm">
                  <option value="true">启用</option>
                  <option value="false">关闭</option>
                </select>
                <small>减少不同服务量纲差异。</small>
              </label>

              <label>
                <span>结果平滑窗口</span>
                <select v-model="selectedModel.params.smoothingWindow">
                  <option value="1">不平滑</option>
                  <option value="3">3 点</option>
                  <option value="5">5 点</option>
                </select>
                <small>业务后处理参数，不改变模型权重。</small>
              </label>

              <label>
                <span>最低置信度</span>
                <input v-model.trim="selectedModel.params.confidenceThreshold" />
                <small>仅保存阈值配置；当前基线不提供概率置信度。</small>
              </label>
            </div>
          </div>
        </div>

        <fieldset v-if="selectedCode==='DailyBaseline'" class="graph-params"><legend>DailyBaseline 专属参数（仅配置，训练服务未接入）</legend><label>图模式<select v-model="selectedModel.params.graphMode"><option value="full_balanced">full_balanced</option><option value="adaptive">adaptive</option><option value="none">none</option></select></label><label>自适应邻居数 adaptive_topk<input v-model.number="selectedModel.params.adaptiveTopk" type="number" min="1" max="64"></label><label>图残差系数<input v-model.number="selectedModel.params.graphResidualFactor" type="number" min="0" max="1" step="0.01"></label><label>MAGE残差系数<input v-model.number="selectedModel.params.mageResidualFactor" type="number" min="0" max="1" step="0.01"></label><small>adaptive_topk 默认 8，范围 1–64，控制自适应图的邻居数量；残差系数范围 0–1，仅保存配置。</small></fieldset><label class="adapter-field">当前执行适配器（训练服务未接入）<select v-model="selectedModel.adapter" aria-label="模型执行适配器"><option value="previous_day">前一日同刻基线（演示）</option><option value="previous_week">前一周同刻基线（演示）</option></select></label><p class="config-version">配置版本 v{{ selectedModel.version }} · {{ selectedModel.updatedAt }}；归一化、图参数、置信度阈值仅保存配置，未执行训练模型推理。</p><div class="actions"><button type="button" class="ghost" :disabled="busy||!auth.can('model:edit')" @click="restoreDefaults">恢复默认值</button>
          <button type="button" class="ghost" :disabled="busy||!auth.can('model:run')" @click="runPrediction">生成预测结果</button>
          <button type="button" :disabled="busy||!auth.can('model:edit')" @click="saveConfig">保存配置</button>
        </div>
      </section>
    </section>

    <section class="result-panel">
      <div class="section-head">
        <div>
          <span class="section-eyebrow">EVALUATION HISTORY</span><h3>预测结果记录</h3>
          <p>点击生成预测结果后读取授权集群采样并计算同期基线回测指标，记录保存在后端。配置保存不会伪造预测成绩。</p>
        </div>
      </div>

      <div class="result-table-wrap">
        <table>
          <thead>
            <tr>
              <th>结果编号</th>
              <th>模型</th>
              <th>配置版本</th><th>参数摘要</th>
              <th>评估时间 / 预测周期</th>
              <th>MAE</th>
              <th>RMSE</th>
              <th>MAPE</th>
              <th>高风险命中</th>
              <th>状态 / 查看</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="result in predictionResults" :key="result.id">
              <td :title="result.id">{{ result.id.slice(0,8) }}…</td>
              <td>{{ result.model }}</td>
              <td>v{{ result.modelVersion }}</td><td class="params-summary" :title="result.params">{{ parameterSummary(result) }}</td>
              <td>{{ result.dataTime }}<br><small>{{ evaluationPeriod(result) }}</small></td>
              <td>{{ result.mae }}</td>
              <td>{{ result.rmse }}</td>
              <td>{{ result.mape }}</td>
              <td>{{ result.highRiskHits }}</td>
              <td><span class="status-tag warning">{{ result.status }}</span><button class="ghost" @click="showEvaluation(result)">预测与实际对比</button></td>
            </tr>
          <tr v-if="!predictionResults.length"><td colspan="10" class="empty-result">暂无评估结果；保存配置不会生成模型精度。</td></tr></tbody>
        </table>
      </div>
    </section>



    <div v-if="comparison" ref="comparisonPanel" class="evaluation-detail"><div class="evaluation-head"><h3>评估详情 · 配置 v{{ comparison.modelVersion }}</h3><button class="ghost" @click="comparison=null">关闭对比</button></div><p>评估时间：{{ comparison.dataTime }} · {{ evaluationPeriod(comparison) }}</p><AdminPredictionCompare :result="comparison"/></div><div v-if="message" class="toast">{{ message }}</div>
  </template></section>
</template>

<script setup>
import {computed,nextTick,onMounted,reactive,ref} from 'vue';import {useAuthStore} from '@/stores/auth';import {adminGet,adminPost} from '@/services/admin';import AdminPredictionCompare from '@/components/admin/AdminPredictionCompare.vue'
const auth=useAuthStore(),selectedCode=ref('DailyBaseline'),message=ref(''),error=ref(''),busy=ref(false),models=reactive([]),predictionResults=reactive([]),comparison=ref(null),comparisonPanel=ref(null),saved=ref([])
const selectedModel=computed(()=>models.find(m=>m.code===selectedCode.value)||models[0]),activeModel=computed(()=>models.find(m=>m.enabled)||models[0])
async function load(){try{const r=await adminGet('/models');models.splice(0,models.length,...r.models);saved.value=JSON.parse(JSON.stringify(r.models));predictionResults.splice(0,predictionResults.length,...r.results.slice().reverse())}catch(e){error.value=e.message}}onMounted(load)
async function persist(activate){if(busy.value)return;const validation=validateParams(selectedModel.value.params);if(validation){error.value=validation;return;}if(!window.confirm(activate?'确认切换当前模型配置？动态服务将采用所选同期基线适配器，未接入训练模型服务。':'确认保存模型参数？'))return;const reason=window.prompt('请输入模型配置变更原因');if(!reason)return;busy.value=true;error.value='';try{const m=selectedModel.value;await adminPost('/models/save',{code:m.code,version:m.version,params:{...m.params},adapter:m.adapter,activate,confirmed:true,reason});await load();message.value='后端已保存配置版本；动态服务下次加载采用最新配置。训练服务未接入，图参数仅保存配置。'}catch(e){error.value=e.message}finally{busy.value=false}}
function activateSelectedModel(){persist(true)}function saveConfig(){persist(false)}
async function runPrediction(){if(busy.value)return;if(JSON.stringify(selectedModel.value)!==JSON.stringify(saved.value.find(m=>m.code===selectedCode.value))){error.value='当前存在未保存参数，请先保存配置再生成预测结果。';return;}busy.value=true;error.value='';try{const r=await adminPost('/models/evaluate',{code:selectedCode.value});predictionResults.unshift(r);await showEvaluation(r);message.value='已读取授权集群真实仿真采样完成因果基线回测；非DailyBaseline/WeeklyBaseline训练成绩'}catch(e){error.value=e.message}finally{busy.value=false}}
async function showEvaluation(r){comparison.value=r;await nextTick();comparisonPanel.value?.scrollIntoView({behavior:'smooth',block:'start'})}
function parameterSummary(r){try{const p=JSON.parse(r.params);return `历史 ${p.seqLen} 点 / 预测 ${p.predLen} 点 / ${p.stepMinutes} 分钟`}catch{return r.params}}
function evaluationPeriod(r){const times=r.evaluation?.times||[];return times.length?`${new Date(times[0]).toLocaleString('sv-SE')} 至 ${new Date(times[times.length-1]).toLocaleString('sv-SE')}`:'周期未提供'}
function validateParams(p){for(const [k,min,max] of [['seqLen',24,168],['predLen',4,24],['confidenceThreshold',0,1],['adaptiveTopk',1,64],['graphResidualFactor',0,1],['mageResidualFactor',0,1]]){if(!Number.isFinite(Number(p[k]))||Number(p[k])<min||Number(p[k])>max)return `${k} 应在 ${min}–${max} 之间`;if(['seqLen','predLen','adaptiveTopk'].includes(k)&&!Number.isInteger(Number(p[k])))return `${k} 应为整数`}return ''}
function restoreDefaults(){if(!window.confirm('恢复当前模型的默认参数？仅修改本地表单，保存后才会生效。'))return;Object.assign(selectedModel.value.params,{seqLen:96,predLen:4,stepMinutes:60,useNorm:'true',smoothingWindow:3,confidenceThreshold:.75,graphMode:'full_balanced',adaptiveTopk:8,graphResidualFactor:.1,mageResidualFactor:.05});error.value='';message.value='默认参数已填入，尚未保存。'}
</script>

<style scoped>
.model-page {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.model-hero,
.model-console,
.config-panel,
.result-panel,
.compare-panel {
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  box-shadow: 0 8px 20px rgba(15, 23, 42, 0.04);
}

.model-hero {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 16px;
  padding: 16px;
}

.section-head {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  align-items: flex-start;
  margin-bottom: 14px;
}

h2,
h3,
h4,
p {
  margin: 0;
}

.model-hero h2 {
  font-size: 20px;
}

p,
small,
li {
  color: #64748b;
  line-height: 1.55;
}

.model-console {
  padding: 16px;
}

.console-head {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  align-items: flex-start;
  margin-bottom: 14px;
}

.model-cards {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.model-card {
  min-height: 154px;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  background: #f8fafc;
  color: #0f172a;
  padding: 14px;
  cursor: pointer;
  transition: border-color 0.18s ease, box-shadow 0.18s ease, background 0.18s ease;
}

.model-card.active {
  border-color: #2563eb;
  background: #eff6ff;
  box-shadow: 0 10px 20px rgba(37, 99, 235, 0.08);
}

.model-card.enabled {
  border-color: #16a34a;
}

.card-head {
  display: flex;
  justify-content: space-between;
  gap: 12px;
}

.card-head h4 {
  font-size: 18px;
  margin-bottom: 5px;
}

.model-desc {
  margin-top: 10px;
  min-height: 44px;
  font-size: 13px;
}

.model-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 12px;
}

.model-meta span {
  border: 1px solid #dbeafe;
  border-radius: 999px;
  background: #ffffff;
  color: #1d4ed8;
  padding: 4px 9px;
  font-size: 12px;
}

.config-panel {
  margin-top: 14px;
  padding: 16px;
  box-shadow: none;
}

.panel-title {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 16px;
}

.status-tag {
  flex: 0 0 auto;
  height: 26px;
  border-radius: 999px;
  padding: 3px 10px;
  font-size: 12px;
}

.status-tag.success {
  color: #15803d;
  background: #f0fdf4;
}

.status-tag.warning {
  color: #b45309;
  background: #fffbeb;
}

.parameter-board {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.parameter-group {
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  background: #ffffff;
  padding: 14px;
}

.graph-group {
  margin-top: 12px;
}

.group-title {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  align-items: flex-start;
  margin-bottom: 12px;
}

.group-title h4 {
  font-size: 15px;
}

.group-title span {
  color: #64748b;
  font-size: 12px;
}

.form-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

label {
  display: flex;
  flex-direction: column;
  gap: 6px;
  color: #334155;
  font-size: 13px;
}

select,
input {
  height: 36px;
  border: 1px solid #cbd5e1;
  border-radius: 6px;
  padding: 0 10px;
  background: #ffffff;
}

button {
  height: 36px;
  border: 1px solid #1d4ed8;
  border-radius: 6px;
  background: #2563eb;
  color: #ffffff;
  padding: 0 14px;
  cursor: pointer;
}

button.ghost {
  color: #334155;
  border-color: #cbd5e1;
  background: #ffffff;
}

.actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 18px;
}

.toast {
  position: fixed;
  right: 24px;
  bottom: 24px;
  z-index: 3000;
  border-radius: 8px;
  background: #0f172a;
  color: #ffffff;
  padding: 11px 14px;
  box-shadow: 0 14px 28px rgba(15, 23, 42, 0.2);
}

.result-panel,
.compare-panel {
  padding: 16px;
}

.result-table-wrap {
  overflow-x: auto;
}

table {
  width: 100%;
  min-width: 980px;
  border-collapse: collapse;
  font-size: 13px;
}

th,
td {
  padding: 10px;
  border-bottom: 1px solid #e2e8f0;
  text-align: left;
  white-space: nowrap;
}

th {
  color: #334155;
  background: #f8fafc;
}

.compare-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.compare-grid article {
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  background: #f8fafc;
  padding: 14px;
}

.compare-grid h4 {
  margin: 0 0 4px;
  font-size: 16px;
}

.compare-grid article > span {
  color: #64748b;
  font-size: 12px;
}

.compare-grid dl {
  display: grid;
  grid-template-columns: 88px minmax(0, 1fr);
  gap: 8px 10px;
  margin: 12px 0 0;
  font-size: 13px;
}

.compare-grid dt {
  color: #64748b;
}

.compare-grid dd {
  margin: 0;
  color: #0f172a;
}

@media (max-width: 1280px) {
  .parameter-board {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 900px) {
  .model-hero,
  .panel-title,
  .section-head {
    flex-direction: column;
    align-items: flex-start;
  }

  .model-cards,
  .parameter-board,
  .form-grid,
  .compare-grid {
    grid-template-columns: 1fr;
  }
}
</style>

<style scoped>.admin-model-error{color:#b91c1c;padding:10px;background:#fef2f2}.adapter-field{display:flex;gap:12px;align-items:center;padding:10px 16px}.adapter-field select{padding:8px;border:1px solid #cbd5e1;background:white;color:#1e293b}.config-version{font-size:13px;color:#64748b;padding:0 16px}button:disabled{opacity:.5;cursor:not-allowed}</style><style scoped>.graph-params{display:flex;gap:16px;flex-wrap:wrap;border:1px solid #e2e8f0;margin:16px;padding:12px}.graph-params label{display:flex;flex-direction:column;gap:6px;font-size:13px}.graph-params input,.graph-params select{padding:7px;border:1px solid #cbd5e1;background:white;color:#1e293b}</style>
<style scoped>.form-grid small{font-size:13px;line-height:1.65;min-height:42px}.form-grid label{align-content:start}.graph-params small{flex-basis:100%;font-size:13px}.params-summary{max-width:240px;overflow:hidden;text-overflow:ellipsis}.evaluation-head{display:flex;justify-content:space-between;align-items:center}.evaluation-detail{scroll-margin-top:20px}.empty-result{text-align:center;padding:24px;color:#64748b}.toast{position:static!important;background:#eff6ff!important;color:#1d4ed8!important;box-shadow:none!important}.model-meta{flex-wrap:wrap}.result-table-wrap{max-width:100%;overflow:auto}</style>

<style scoped>.parameter-board .form-grid label{display:grid!important;grid-template-columns:minmax(0,1fr)!important;grid-template-rows:auto 36px auto;gap:8px!important;align-items:start!important;min-width:0}.parameter-board .form-grid label>span{line-height:1.5;min-height:38px}.parameter-board .form-grid select,.parameter-board .form-grid input{width:100%;box-sizing:border-box;min-width:0}.parameter-board .form-grid small{min-height:0}.adapter-field{flex-direction:row!important;justify-content:flex-start;flex-wrap:wrap;text-align:left}.graph-params label{min-width:170px}.graph-params input,.graph-params select{width:100%;box-sizing:border-box}.result-panel table td:nth-child(2){white-space:normal;min-width:180px;max-width:220px}.result-panel table td:nth-child(5){white-space:normal;min-width:170px}.result-panel table td:last-child{white-space:normal;min-width:220px}.result-panel table td:last-child .status-tag{display:inline-block;margin-bottom:6px;font-size:12px}.result-panel .section-head p{font-size:13px}.model-console,.result-panel,.evaluation-detail{min-width:0}
</style>
