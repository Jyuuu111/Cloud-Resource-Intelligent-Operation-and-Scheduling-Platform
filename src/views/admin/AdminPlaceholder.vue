<template><section class="module-page" :class="{'four-page':optimized}"><AuthorizationPanel v-if="module==='roles'"/><template v-else><div class="panel"><div class="section-head"><div><span v-if="optimized" class="section-eyebrow">{{ ({riskRules:'POLICY & GOVERNANCE',dataSources:'DATA CONNECTIONS',workorderRules:'WORKFLOW POLICY',audit:'AUDIT TRAIL',system:'SERVICE HEALTH'})[module] }}</span><h3>{{ config.title || route.meta.title }}</h3><p>{{ config.description || (module==='audit'?'查看真实操作记录、变更内容与执行结果。':'配置由后端保存，所有操作按当前账号授权范围校验。') }}</p></div><AdminPageActions><button class="ghost" @click="load">刷新</button><button v-if="editable&&canCreate" @click="openForm()">新增配置</button><button class="ghost" v-if="module==='dataSources'&&auth.can('data:view')" @click="router.push('/baselib')">前往基础库维护</button><button v-if="module==='audit'&&auth.can('audit:export')" @click="exportLogs">导出当前筛选</button><button v-if="module==='system'&&auth.can('system:retry')" :disabled="busy" @click="retry">{{ busy?'检查中…':'重新检查服务' }}</button></AdminPageActions></div><p v-if="module==='dataSources'" class="note">数据源配置与基础库业务维护分开管理。连接检查是真实本地查询；立即同步为明确标识的模拟读取，不连接外部采集服务。</p><p v-if="module==='workorderRules'" class="note">策略设置用于确认告警时的仿真任务触发；工单分配、运维反馈与审核仍在业务工单模块完成。超时提醒仅配置，无外部通知接口。</p><div v-if="config.ruleBrief" class="brief-card"><strong>{{ config.ruleBrief.formula }}</strong><p>{{ config.ruleBrief.scope }}</p></div></div><template v-if="module==='system'"><div class="monitor-overview"><article v-for="item in monitorStats" :key="item.label"><span>{{ item.label }}</span><strong :class="item.tone">{{ item.value }}</strong></article></div><div class="service-cards"><button v-for="service in config.rows" :key="service.id" class="service-card" @click="showDetail(service)"><div><strong>{{ service['服务'] }}</strong><span :class="['status-tag',statusClass(service['状态'])]">{{ service['状态'] }}</span></div><p>{{ service['数据性质'] }}</p><dl><dt>响应时间</dt><dd>{{ service['状态']==='未接入'||service['响应时间(ms)']==null?'不适用':service['响应时间(ms)']+' ms' }}</dd><dt>最近检查</dt><dd>{{ service['最近检查时间'] }}</dd></dl><span class="link-label">查看服务详情 →</span></button></div></template><p v-if="error" role="alert" class="form-error">{{ error }}</p><p v-if="notice" role="status" class="notice">{{ notice }}</p><section class="panel"><div v-if="optimized" class="list-heading"><div><h3>{{ ({riskRules:'风险规则',dataSources:'数据源列表',workorderRules:'工单规则',audit:'操作记录',system:'服务详情'})[module] }}<span class="record-count">{{ filtered.length }}</span></h3><p>{{ module==='audit'?'按操作人、模块与结果追踪审计事件':module==='system'?'查看服务状态、错误详情与最近检查记录':'管理当前授权范围内的配置与记录' }}</p></div></div><form :class="['filters',{'audit-filters':module==='audit'}]" @submit.prevent="search"><label>关键字<input v-model.trim="draft.keyword" aria-label="管理列表关键字" placeholder="搜索记录或配置"></label><label>{{ module==='audit'?'执行结果':'状态' }}<select v-model="draft.status" aria-label="管理列表状态"><option value="">全部状态/结果</option><option v-for="status in statuses" :key="status">{{ status }}</option></select></label><template v-if="module==='audit'"><label>操作人<input v-model.trim="draft.actor" placeholder="输入操作人" aria-label="审计操作人"></label><label>业务模块<input v-model.trim="draft.module" placeholder="例如：权限、模型" aria-label="审计模块"></label><label>操作类型<input v-model.trim="draft.action" placeholder="输入操作类型" aria-label="审计操作类型"></label><label>开始日期<input v-model="draft.start" type="date" aria-label="审计开始日期"></label><label>结束日期<input v-model="draft.end" type="date" aria-label="审计结束日期"></label></template><div class="filter-actions"><button type="submit">查询</button><button class="ghost" type="button" @click="reset">重置</button></div></form><div v-if="loading" class="state">加载中…</div><div v-else class="table-wrap"><p v-if="module==='dataSources'" class="table-hint">字段较多时可横向滚动查看质量状态及操作。</p><table :class="{'source-table':module==='dataSources'}"><thead><tr><th v-for="col in columns" :key="col.key">{{ col.label }}</th><th v-if="editable">版本 / 范围</th><th class="operation-col">操作</th></tr></thead><tbody><tr v-for="row in paged" :key="row.id"><td v-for="col in columns" :key="col.key"><span v-if="['状态','result'].includes(col.key)" :class="['status-tag',statusClass(row[col.key])]">{{ row[col.key] }}</span><button v-else-if="module==='dataSources'&&col.key==='数据源'" class="link-btn source-name" @click="showDetail(row)">{{ row[col.key] }}</button><span v-else-if="col.key==='风险等级'" :class="['status-tag',row[col.key]==='高风险'?'danger':row[col.key]==='中风险'?'warning':'success']">{{ row[col.key] }}</span><div v-else-if="col.key==='__connection'" class="cell-stack"><span :class="['status-tag',sourceStates(row).connection==='本地连接可用'?'success':'warning']">{{ sourceStates(row).connection }}</span><small>配置状态 · {{ row['状态'] }}</small></div><div v-else-if="col.key==='__sync'" class="cell-stack"><span>{{ row['最后同步']||'尚未同步' }}</span><small>{{ row['同步周期'] }} 分钟 / {{ sourceStates(row).sync }}</small></div><div v-else-if="col.key==='__quality'" class="cell-stack"><span>缺失 {{ row['缺失率']??'待检查' }} · 重复 {{ row['重复率']??'待检查' }}</span><small>{{ sourceStates(row).quality }}</small></div><span v-else-if="module==='system'&&col.key==='响应时间(ms)'&&row['状态']==='未接入'" title="尚未接入远端服务；原始本地检查耗时保留在详情中">不适用</span><template v-else>{{ row[col.key] ?? '—' }}</template><small v-if="module==='dataSources'&&col.key==='数据源'" class="cell-subtext">{{ row['类型'] }}</small></td><td v-if="editable">v{{ row.version }} · {{ row['适用区域'] }}</td><td class="operation-col"><button v-if="!optimized||module!=='dataSources'" class="link-btn" @click="showDetail(row)">查看</button><button v-if="editable&&canEdit&&(!optimized||module!=='dataSources')" class="link-btn" :disabled="!canEditRow(row)" @click="openForm(row)">编辑</button><template v-if="optimized"><button v-for="entry in primaryActions(row)" :key="entry" class="link-btn" :class="{danger:entry==='停用'}" @click="act(entry,row)">{{ entry }}</button><details v-if="secondaryActions(row).length" class="row-more"><summary>更多</summary><div class="more-menu"><button v-for="entry in secondaryActions(row)" :key="entry" :class="['link-btn',{danger:['删除','停用','暂停同步'].includes(entry)}]" @click="closeMenu($event);act(entry,row)">{{ entry }}</button></div></details></template><template v-else><button v-for="action in actions(row)" :key="action" class="link-btn" :class="{danger:['删除','停用'].includes(action)}" @click="act(action,row)">{{ action }}</button></template></td></tr><tr v-if="!filtered.length"><td :colspan="columns.length+2" class="state">暂无符合条件的数据</td></tr></tbody></table></div><footer class="admin-pagination"><span>共 {{ filtered.length }} 条 · 第 {{ page }}/{{ pages }} 页</span><label>每页 <select v-model.number="pageSize" @change="page=1"><option :value="10">10</option><option :value="20">20</option><option :value="50">50</option></select></label><button class="ghost" :disabled="page===1" @click="page--">上一页</button><button class="ghost" :disabled="page>=pages" @click="page++">下一页</button></footer></section>
<Teleport to="body"><div v-if="detail" :class="['modal-mask', {'enterprise-modal':optimized}]" @click.self="detail=null"><section class="drawer" role="dialog" aria-modal="true" aria-label="管理记录详情"><div class="drawer-head"><h3>{{ detailTitle }}</h3><button class="icon-btn" @click="detail=null">关闭</button></div><dl class="detail-list"><template v-for="(value,key) in detailFields" :key="key"><dt>{{ key }}</dt><dd><pre v-if="typeof value==='object'">{{ format(value) }}</pre><template v-else>{{ value }}</template></dd></template></dl><template v-if="detail.trialRows"><h4>可能命中的对象（{{ detail.trialRows.length }}）</h4><p class="note">按现有 15 分钟仿真采样试算；不会生成告警或保存规则。多条启用规则同时命中时，现有服务取最高风险等级。</p><div class="table-wrap trial-table"><table><thead><tr><th>对象</th><th>类型</th><th>区域</th><th>符合条件时长(h)</th><th>规则等级</th></tr></thead><tbody><tr v-for="r in detail.trialRows" :key="r.id"><td>{{ r.name }}</td><td>{{ r.kind }}</td><td>{{ r.region }}</td><td>{{ r.duration }}</td><td>{{ r.level }}</td></tr><tr v-if="!detail.trialRows.length"><td colspan="5">暂无命中对象</td></tr></tbody></table></div></template><template v-if="detail.before||detail.after"><h4>变更前后差异</h4><table><thead><tr><th>字段</th><th>修改前</th><th>修改后</th></tr></thead><tbody><tr v-for="diff in differences" :key="diff.key"><td>{{ diff.key }}</td><td>{{ format(diff.before) }}</td><td>{{ format(diff.after) }}</td></tr></tbody></table></template><template v-if="detail.trend"><h4>最近检查趋势</h4><table><tr><th>时间</th><th>响应耗时</th><th>可用</th><th>详情</th></tr><tr v-for="t in detail.trend" :key="t.id"><td>{{ t.time }}</td><td>{{ t.elapsed }} ms</td><td>{{ t.success?'是':'否' }}</td><td>{{ t.detail }}</td></tr></table></template></section></div><div v-if="formVisible" :class="['modal-mask', {'enterprise-modal':optimized}]"><form class="dialog" role="dialog" aria-modal="true" aria-label="管理配置表单" @submit.prevent="save"><div class="drawer-head"><h3>{{ editing?'编辑':'新增' }}{{ config.title }}</h3><button type="button" class="icon-btn" :disabled="busy" @click="formVisible=false">关闭</button></div><div class="form-grid"><label v-for="field in config.formFields" :key="field.key"><span>{{ field.label }}</span><select v-if="field.options" v-model="form[field.key]" :aria-label="field.label"><option v-for="option in field.options" :key="option">{{ option }}</option></select><textarea v-else-if="field.type==='textarea'" v-model="form[field.key]" :aria-label="field.label"></textarea><input v-else v-model="form[field.key]" :aria-label="field.label" :type="field.type||'text'" :required="field.key!=='说明'" :maxlength="2000" :min="field.key==='同步周期'?1:undefined" :max="field.key==='同步周期'?10080:undefined" :step="field.key==='同步周期'?1:'any'"></label></div><p v-if="module==='riskRules'" class="note">范围采用 [下限, 上限)，时长按 15 分钟递增；同一区间可按不同时长升级风险。</p><label v-if="module==='riskRules'" class="confirm-field"><input v-model="enableAfterSave" type="checkbox">保存后启用规则（将执行现有启用操作）</label><p v-if="overlaps.length" class="overlap-warning">与 {{ overlaps.length }} 条启用规则存在数值区间交集，请核对区域和持续时间。既有分级升级规则允许交集。</p><label v-if="overlaps.length" class="confirm-field"><input v-model="overlapConfirmed" type="checkbox">我已核对区间交集及升级逻辑</label><p v-if="module==='dataSources'" class="note">{{ form['类型']==='SQLite仿真库'?'当前连接器使用项目已有仿真库，不接收任意数据库路径；保存后可测试已保存配置。':'外部连接器未接入，当前只保存说明及周期，不会连接外部服务。' }}</p><button v-if="module==='riskRules'" type="button" class="ghost" :disabled="busy" @click="tryRule({...form})">试算当前规则</button><button v-if="module==='dataSources'&&editing&&auth.can('data:sync')" type="button" class="ghost" :disabled="busy||!canEditRow(editing)" @click="testSavedSource">测试已保存连接</button><label class="reason-field">变更原因<textarea v-model.trim="reason" aria-label="配置变更原因" required></textarea></label><label class="confirm-field"><input v-model="confirmed" type="checkbox">我已确认配置及适用区域</label><p v-if="saveError" class="form-error" role="alert">{{ saveError }}</p><div class="dialog-actions"><button type="button" class="ghost" :disabled="busy" @click="formVisible=false">取消</button><button :disabled="busy">{{ busy?'保存中…':'确认保存配置' }}</button></div></form></div><div v-if="action" :class="['modal-mask', {'enterprise-modal':optimized}]"><form class="confirm-dialog" role="dialog" aria-modal="true" aria-label="管理操作确认" @submit.prevent="confirmAction"><h3>{{ action.name }}</h3><p>确认对 {{ action.row[config.primaryField]||action.row.id }} 执行此操作？</p><p v-if="action.name==='立即同步'">本次仅执行本地仿真数据读取与质量检查，不连接外部采集系统。</p><textarea v-model.trim="reason" aria-label="操作原因" placeholder="请填写操作原因" required></textarea><p v-if="saveError" role="alert" class="form-error">{{ saveError }}</p><div class="dialog-actions"><button type="button" class="ghost" :disabled="busy" @click="action=null">取消</button><button :disabled="busy">{{ busy?'处理中…':'确认执行' }}</button></div></form></div></Teleport></template></section></template>
<script setup>
import AdminPageActions from '@/components/admin/AdminPageActions.vue';import {computed,reactive,ref,watch} from 'vue';import {useRoute,useRouter} from 'vue-router';import {useAuthStore} from '@/stores/auth';import {adminGet,adminPost,adminExport} from '@/services/admin';import {backend,refresh} from '@/services/platform';import {trialRule,validateRule,overlappingRules,sourceStates} from '@/components/admin/configPreview';import AuthorizationPanel from '@/components/admin/AuthorizationPanel.vue'
const route=useRoute(),router=useRouter(),auth=useAuthStore(),module=computed(()=>route.meta.pageKey),config=ref({rows:[],columns:[],formFields:[],rowActions:[]}),loading=ref(false),busy=ref(false),error=ref(''),notice=ref(''),page=ref(1),pageSize=ref(10),detail=ref(null),detailTitle=ref('详情'),formVisible=ref(false),editing=ref(null),form=reactive({}),reason=ref(''),confirmed=ref(false),saveError=ref(''),action=ref(null),enableAfterSave=ref(false),overlapConfirmed=ref(false)
const monitorStats=computed(()=>{const rows=config.value.rows||[];return [{label:'服务总数',value:rows.length,tone:''},{label:'正常服务',value:rows.filter(r=>r['状态']==='正常').length,tone:'success'},{label:'异常服务',value:rows.filter(r=>r['状态']==='异常').length,tone:'danger'},{label:'未接入服务',value:rows.filter(r=>r['状态']==='未接入').length,tone:'warning'}]});
const optimized=computed(()=>['riskRules','dataSources','workorderRules','audit','system'].includes(module.value)),detailFields=computed(()=>Object.fromEntries(Object.entries(detail.value||{}).filter(([k])=>k!=='trialRows'))),overlaps=computed(()=>module.value==='riskRules'&&formVisible.value?overlappingRules(form,config.value.rows,editing.value?.id):[])
const empty=()=>({keyword:'',status:'',actor:'',module:'',action:'',start:'',end:''}),draft=reactive(empty()),applied=ref(empty()),editable=computed(()=>['riskRules','dataSources','workorderRules'].includes(module.value)),prefix=computed(()=>({riskRules:'risk',dataSources:'data',workorderRules:'workorder-rule'}[module.value])),canCreate=computed(()=>auth.can(prefix.value+':create')),canEdit=computed(()=>auth.can(prefix.value+':edit')),columns=computed(()=>module.value==='dataSources'?[{key:'数据源',label:'数据源 / 类型'},{key:'__connection',label:'连接状态'},{key:'__sync',label:'同步记录 / 周期'},{key:'__quality',label:'数据质量'}]:config.value.columns||[]),statuses=computed(()=>[...new Set(config.value.rows.map(r=>r['状态']||r.result).filter(Boolean))]),filtered=computed(()=>config.value.rows.filter(r=>{const f=applied.value;return (!f.keyword||JSON.stringify(r).includes(f.keyword))&&(!f.status||(r['状态']||r.result)===f.status)&&['actor','module','action'].every(k=>!f[k]||String(r[k]).includes(f[k]))&&(!f.start||r.time>=f.start)&&(!f.end||r.time<=f.end+' 23:59:59')})),pages=computed(()=>Math.max(1,Math.ceil(filtered.value.length/pageSize.value))),paged=computed(()=>filtered.value.slice((page.value-1)*pageSize.value,page.value*pageSize.value)),differences=computed(()=>[...new Set([...Object.keys(detail.value?.before||{}),...Object.keys(detail.value?.after||{})])].filter(k=>JSON.stringify(detail.value?.before?.[k])!==JSON.stringify(detail.value?.after?.[k])).map(key=>({key,before:detail.value?.before?.[key],after:detail.value?.after?.[key]})))
let sequence=0;async function load(){if(module.value==='roles')return;const id=++sequence;loading.value=true;error.value='';try{const result=await adminGet('/modules/'+module.value);if(id===sequence)config.value=result}catch(e){if(id===sequence)error.value=e.message}finally{if(id===sequence)loading.value=false}}watch(module,()=>{notice.value='';saveError.value='';config.value={rows:[],columns:[],formFields:[],rowActions:[]};reset();detail.value=null;formVisible.value=false;action.value=null;if(module.value==='audit'&&route.query.keyword){draft.keyword=String(route.query.keyword);search()}load()},{immediate:true});watch(pages,n=>{if(page.value>n)page.value=n})
function primaryActions(row){const list=actions(row);return module.value==='dataSources'?list.filter(a=>['测试连接','立即同步'].includes(a)):list.filter(a=>a===(row['状态']==='启用'?'停用':'启用'))}
function secondaryActions(row){return [...(module.value==='dataSources'?['查看',...(canEdit.value&&canEditRow(row)?['编辑']:[])]:[]),...actions(row).filter(a=>!primaryActions(row).includes(a)&&!(['riskRules','workorderRules'].includes(module.value)&&['启用','停用'].includes(a))),...(module.value==='riskRules'?['规则试算']:[])]}
function closeMenu(event){event.target.closest('details')?.removeAttribute('open')}
async function tryRule(row){const invalid=validateRule(row,[],null);if(invalid){saveError.value=invalid;error.value=invalid;return}if(!auth.can('risk:view')||!auth.can('business:view')){error.value='当前账号没有读取业务采样的权限';return}busy.value=true;try{await refresh('balance');detailTitle.value='规则试算（仿真数据预览）';detail.value={规则:row['规则名称'],范围:`${row['下限(%)']}% ≤ 负载偏斜度 < ${row['上限(%)']}%`,时间条件:`${row['统计方式']} ≥ ${row['持续时长(h)']} 小时`,数据说明:'仅使用当前账号授权范围内可见的采样，试算不改变历史告警',trialRows:trialRule(row,backend.pages.balance?.records||[])}}catch(e){error.value=e.message;saveError.value=e.message}finally{busy.value=false}}
async function testSavedSource(){busy.value=true;saveError.value='';try{const result=await adminPost('/modules/dataSources/action',{id:editing.value.id,version:editing.value.version,action:'测试连接',reason:'编辑表单测试已保存连接',confirmed:true});notice.value=result.message;await load();editing.value=config.value.rows.find(r=>r.id===editing.value.id)||editing.value}catch(e){saveError.value=e.message;await load();editing.value=config.value.rows.find(r=>r.id===editing.value.id)||editing.value}finally{busy.value=false}}
function search(){if(draft.start&&draft.end&&draft.start>draft.end){error.value='开始日期不能晚于结束日期';return}applied.value={...draft};page.value=1;error.value=''}function reset(){Object.assign(draft,empty());applied.value=empty();page.value=1}
function statusClass(s){return ['正常','成功','启用','本地连接可用'].includes(s)?'success':['停用','失败','异常'].includes(s)?'danger':'warning'}
function canEditRow(row){return auth.currentUser?.scope?.type==='ALL'||row['适用区域']!=='全部'}
function actions(row){return (config.value.rowActions||[]).filter(a=>['变更记录','同步日志','查看告警','查看命中'].includes(a)||a==='重新检查'&&auth.can('system:retry')||a==='删除'&&auth.can(prefix.value+':delete')&&canEditRow(row)||['测试连接','立即同步'].includes(a)&&auth.can('data:sync')&&canEditRow(row)||['启用','停用','暂停同步'].includes(a)&&canEdit.value&&canEditRow(row))}
function showDetail(row){detailTitle.value=module.value==='dataSources'?'数据源与质量详情':'记录详情';if(module.value==='audit'){detail.value={操作时间:row.time,操作人:row.actor,业务模块:row.module,操作类型:row.action,执行结果:row.result,操作对象:row.after?.id||row.after?.code||row.before?.id||row.before?.code||'见变更内容',操作说明或失败原因:row.reason||'未提供',授权范围:row.clusterIds||[],before:row.before,after:row.after,完整记录:row};return}if(module.value!=='dataSources'){detail.value=row;return}const state=sourceStates(row);detail.value={数据源:row['数据源'],连接器:row['类型'],连接状态:state.connection,同步状态:state.sync,质量状态:state.quality,同步周期:row['同步周期']+' 分钟（配置值）',采样周期:row.quality?.intervalMinutes ? row.quality.intervalMinutes+' 分钟（本地样本）' : '执行测试连接后可查看',数据覆盖时间:row.quality?.coverageStart ? row.quality.coverageStart+' 至 '+row.quality.coverageEnd : '执行测试连接后可查看',授权集群数:row.quality?.clusterCount,授权服务数:row.quality?.serviceCount,采样点数:row.quality?.sampleCount,缺失率:row['缺失率']??'待检查',重复率:row['重复率']??'待检查',质量口径:row.quality?.qualityBasis||'执行测试连接后读取本地仿真库统计',字段关联:'统一仿真数据可关联服务、集群、资源池；当前接口未返回源级响应时延字段映射',版本:row.version,适用范围:row['适用区域'],更新时间:row.updatedAt,最近同步日志:row.logs?.slice(-5)||[],说明:row['说明']||'—'}}function format(v){return v===undefined?'—':typeof v==='object'?JSON.stringify(v,null,2):String(v)}
function openForm(row){editing.value=row||null;Object.keys(form).forEach(k=>delete form[k]);for(const f of config.value.formFields)form[f.key]=row?.[f.key]??(f.key==='适用区域'?(auth.currentUser.scope.type==='ALL'?'全部':auth.currentUser.scope.regionIds.join(',')):f.options?.[0]??'');reason.value='';confirmed.value=false;overlapConfirmed.value=false;enableAfterSave.value=row?.['状态']==='启用';saveError.value='';formVisible.value=true}
async function save(){const invalid=module.value==='riskRules'?validateRule(form,config.value.rows,editing.value?.id):'';if(invalid){saveError.value=invalid;return}if(overlaps.value.length&&!overlapConfirmed.value){saveError.value='请确认区间交集及升级逻辑';return}if(!confirmed.value){saveError.value='请确认配置及适用区域';return}busy.value=true;saveError.value='';try{const savedRow=await adminPost('/modules/'+module.value+'/save',{id:editing.value?.id,version:editing.value?.version,row:{...form},reason:reason.value,confirmed:true});editing.value=savedRow;if(module.value==='riskRules'&&(savedRow['状态']==='启用')!==enableAfterSave.value)await adminPost('/modules/riskRules/action',{id:savedRow.id,version:savedRow.version,action:enableAfterSave.value?'启用':'停用',reason:reason.value,confirmed:true});formVisible.value=false;notice.value='配置已保存到后端，变更已记录审计';await load()}catch(e){saveError.value=editing.value?'保存或状态设置未完成：'+e.message:e.message;await load()}finally{busy.value=false}}
function act(name,row){if(name==='查看'){showDetail(row);return}if(name==='编辑'){openForm(row);return}if(name==='规则试算'){tryRule(row);return}if(name==='查看告警'){router.push({path:'/balance',query:{ruleId:String(row.id)}});return}if(name==='查看命中'){router.push({path:'/workorder',query:{policyId:String(row.id)}});return}if(name==='变更记录'||name==='同步日志'){detailTitle.value=name;detail.value={记录:row[config.value.primaryField],版本:row.version,记录列表:name==='变更记录'?row.history:row.logs};return}if(name==='重新检查'){retry();return}action.value={name,row};reason.value='';saveError.value=''}
async function confirmAction(){busy.value=true;saveError.value='';try{const r=await adminPost('/modules/'+module.value+'/action',{id:action.value.row.id,version:action.value.row.version,action:action.value.name,reason:reason.value,confirmed:true});action.value=null;notice.value=r.message;await load()}catch(e){saveError.value=e.message;await load()}finally{busy.value=false}}
async function retry(){if(busy.value)return;busy.value=true;try{config.value=await adminPost('/monitor/retry',{});notice.value='已执行真实本地服务检查'}catch(e){error.value=e.message}finally{busy.value=false}}
async function exportLogs(){try{await adminExport({...applied.value,result:applied.value.status});notice.value='已导出授权范围内的审计日志'}catch(e){error.value=e.message}}
</script>
<style scoped>
.module-page {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.toolbar,
.panel,
.summary-grid article {
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  box-shadow: 0 8px 20px rgba(15, 23, 42, 0.04);
}

.toolbar {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  padding: 16px;
}

.toolbar h2,
.panel h3 {
  margin: 0;
  font-size: 18px;
}

.toolbar p {
  margin: 6px 0 0;
  color: #64748b;
  font-size: 13px;
}

.toolbar-actions,
.dialog-actions,
.filters {
  display: flex;
  gap: 10px;
}

button {
  height: 34px;
  border: 1px solid #1d4ed8;
  color: #ffffff;
  background: #2563eb;
  border-radius: 6px;
  padding: 0 12px;
  cursor: pointer;
}

button.ghost {
  color: #334155;
  background: #ffffff;
  border-color: #cbd5e1;
}

button.danger {
  background: #dc2626;
  border-color: #b91c1c;
}

.summary-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
}

.summary-grid article {
  padding: 14px;
}

.summary-grid span {
  display: block;
  color: #64748b;
  font-size: 12px;
}

.summary-grid strong {
  display: block;
  margin-top: 8px;
  font-size: 22px;
}

.role-panel {
  padding-top: 14px;
}

.role-tree-panel {
  overflow-x: auto;
}

.role-layer-board {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0;
  min-width: 980px;
}

.role-layer {
  position: relative;
  width: 100%;
  border: 0;
  background: transparent;
  padding: 22px 0 0;
}

.role-layer-title {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  position: absolute;
  top: 22px;
  left: 0;
  min-width: 140px;
}

.role-layer-title span {
  border-radius: 999px;
  background: #0f172a;
  color: #ffffff;
  padding: 3px 8px;
  font-size: 12px;
  font-weight: 800;
}

.role-layer-title strong {
  color: #0f172a;
  font-size: 14px;
}

.role-layer-grid {
  position: relative;
  display: grid;
  grid-template-columns: repeat(var(--role-count), minmax(0, 1fr));
  gap: 14px;
  width: min(100%, max(320px, calc(var(--role-count) * 240px + (var(--role-count) - 1) * 14px)));
  margin: 0 auto;
  padding-top: 22px;
}

.role-layer:not(:first-child)::before {
  content: '';
  position: absolute;
  top: 0;
  left: 50%;
  width: 1px;
  height: 22px;
  background: #bfdbfe;
}

.role-layer-grid::before {
  content: '';
  position: absolute;
  top: 0;
  left: calc(50% / var(--role-count));
  right: calc(50% / var(--role-count));
  height: 1px;
  background: #bfdbfe;
}

.role-layer-grid::after {
  content: '';
  position: absolute;
  top: 0;
  left: 50%;
  width: 1px;
  height: 22px;
  background: #bfdbfe;
}

.role-layer:first-child .role-layer-grid {
  width: min(420px, 100%);
}

.role-layer:first-child .role-layer-grid::before,
.role-layer:first-child .role-layer-grid::after {
  display: none;
}

.single-role-layer .role-layer-grid::before {
  display: none;
}

.role-layer:first-child {
  padding-top: 0;
}

.role-layer:first-child .role-layer-title {
  top: 0;
}

.role-node {
  position: relative;
  min-height: 112px;
  border: 1px solid #dbeafe;
  border-radius: 8px;
  background: linear-gradient(180deg, #ffffff, #f8fafc);
  padding: 14px;
  box-shadow: 0 8px 18px rgba(15, 23, 42, 0.04);
  cursor: pointer;
  transition: border-color 0.2s ease, box-shadow 0.2s ease, transform 0.2s ease;
}

.role-node::before {
  content: '';
  position: absolute;
  top: -22px;
  left: 50%;
  width: 1px;
  height: 22px;
  background: #bfdbfe;
}

.role-layer:first-child .role-node::before {
  display: none;
}

.role-node span {
  display: inline-flex;
  border-radius: 999px;
  background: #eff6ff;
  color: #1d4ed8;
  padding: 3px 8px;
  font-size: 12px;
  font-weight: 700;
}

.role-node strong {
  display: block;
  margin-top: 8px;
  color: #0f172a;
  font-size: 16px;
}

.role-node em {
  position: absolute;
  top: 14px;
  right: 14px;
  color: #64748b;
  font-size: 12px;
  font-style: normal;
}

.role-node p {
  margin: 10px 0 0;
  color: #475569;
  font-size: 13px;
  line-height: 1.6;
}

.role-node.active {
  border-color: #2563eb;
  box-shadow: 0 12px 26px rgba(37, 99, 235, 0.15);
  transform: translateY(-1px);
}

.role-detail-card {
  align-self: stretch;
  position: relative;
  margin-top: 18px;
  border: 1px solid #dbeafe;
  border-radius: 8px;
  background: #ffffff;
  padding: 16px;
  box-shadow: 0 8px 18px rgba(15, 23, 42, 0.04);
}

.role-detail-head {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  align-items: flex-start;
}

.role-detail-head span {
  display: inline-flex;
  border-radius: 999px;
  background: #eff6ff;
  color: #1d4ed8;
  padding: 3px 8px;
  font-size: 12px;
  font-weight: 700;
}

.role-detail-head h4 {
  margin: 8px 0 0;
  color: #0f172a;
  font-size: 18px;
}

.role-detail-head em {
  color: #64748b;
  font-size: 13px;
  font-style: normal;
}

.role-detail-card p {
  margin: 12px 0 0;
  color: #475569;
  font-size: 13px;
  line-height: 1.7;
}

.role-detail-card dl {
  display: grid;
  grid-template-columns: 88px minmax(0, 1fr);
  gap: 8px 12px;
  margin: 14px 0 0;
  color: #64748b;
  font-size: 13px;
}

.role-detail-card dt {
  color: #64748b;
}

.role-detail-card dd {
  margin: 0;
  color: #0f172a;
}

.role-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 10px;
}

.role-tags i {
  border-radius: 999px;
  background: #f1f5f9;
  color: #475569;
  padding: 3px 7px;
  font-size: 11px;
  font-style: normal;
}

.role-structure-note {
  align-self: stretch;
  margin-top: 18px;
  border: 1px dashed #cbd5e1;
  border-radius: 8px;
  background: #ffffff;
  color: #475569;
  padding: 10px 12px;
  font-size: 13px;
}

.theme-emergency {
  border-color: #fdba74;
  background: linear-gradient(180deg, #fff7ed, #ffffff);
}

.theme-security,
.theme-ops {
  border-color: #bfdbfe;
}

.theme-audit,
.theme-model {
  border-color: #ddd6fe;
  background: linear-gradient(180deg, #faf5ff, #ffffff);
}

.theme-data {
  border-color: #99f6e4;
  background: linear-gradient(180deg, #f0fdfa, #ffffff);
}

.theme-business,
.theme-approve,
.theme-workorder {
  border-color: #bbf7d0;
  background: linear-gradient(180deg, #f0fdf4, #ffffff);
}

.section-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
  margin-bottom: 12px;
}

.section-head h3 {
  margin: 0;
}

.section-head p {
  margin: 6px 0 0;
  color: #64748b;
  font-size: 13px;
}

.section-actions {
  flex: 0 0 auto;
}

.node-delete {
  position: absolute;
  top: 10px;
  right: 10px;
  height: 26px;
  border-color: #fecaca;
  background: #fff1f2;
  color: #be123c;
  padding: 0 8px;
  font-size: 12px;
}

.role-node em {
  right: 58px;
}

.role-dialog {
  width: min(680px, calc(100vw - 28px));
}

.permission-level {
  display: inline-flex;
  min-width: 42px;
  justify-content: center;
  border-radius: 999px;
  padding: 3px 8px;
  font-size: 12px;
  font-weight: 700;
}

.permission-level.level-owner {
  color: #7c2d12;
  background: #ffedd5;
}

.permission-level.level-edit {
  color: #1d4ed8;
  background: #dbeafe;
}

.permission-level.level-view {
  color: #15803d;
  background: #dcfce7;
}

.permission-level.level-none {
  color: #64748b;
  background: #f1f5f9;
}

.permission-notes {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px 14px;
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px solid #e2e8f0;
}

.permission-notes p {
  margin: 0;
  color: #475569;
  font-size: 13px;
  line-height: 1.6;
}

.rule-brief {
  display: block;
}

.brief-card {
  min-height: 112px;
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  box-shadow: 0 8px 20px rgba(15, 23, 42, 0.04);
  padding: 14px;
}

.brief-card span {
  display: block;
  color: #64748b;
  font-size: 12px;
  margin-bottom: 8px;
}

.brief-card strong {
  display: inline-block;
  border-radius: 6px;
  background: #f1f5f9;
  color: #0f172a;
  padding: 6px 9px;
  font-size: 13px;
}

.brief-card p {
  margin: 10px 0 0;
  color: #475569;
  font-size: 13px;
  line-height: 1.7;
}

.panel {
  padding: 16px;
  overflow-x: auto;
}

.filters {
  margin-bottom: 14px;
}

input,
select,
textarea {
  border: 1px solid #cbd5e1;
  border-radius: 6px;
  padding: 0 10px;
  font: inherit;
}

input,
select {
  height: 34px;
}

textarea {
  padding-top: 8px;
  resize: vertical;
}

.table-wrap {
  overflow-x: auto;
}

table {
  width: 100%;
  min-width: 920px;
  border-collapse: collapse;
  font-size: 13px;
}

th,
td {
  text-align: left;
  padding: 11px 10px;
  border-bottom: 1px solid #e2e8f0;
  white-space: nowrap;
}

th {
  color: #334155;
  background: #f8fafc;
}

.operation-col {
  position: sticky;
  right: 0;
  background: #ffffff;
  min-width: 210px;
}

.link-btn {
  height: auto;
  padding: 0 6px;
  border: 0;
  color: #2563eb;
  background: transparent;
}

.link-btn.danger {
  color: #dc2626;
}

.status-tag {
  display: inline-flex;
  border-radius: 999px;
  padding: 3px 8px;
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

.status-tag.danger {
  color: #b91c1c;
  background: #fef2f2;
}

.status-tag.default {
  color: #475569;
  background: #f1f5f9;
}

.state {
  padding: 30px;
  text-align: center;
  color: #64748b;
}

.modal-mask {
  position: fixed;
  inset: 0;
  z-index: 2000;
  display: flex;
  justify-content: flex-end;
  background: rgba(15, 23, 42, 0.28);
}

.drawer,
.dialog,
.confirm-dialog {
  background: #ffffff;
  box-shadow: -18px 0 36px rgba(15, 23, 42, 0.14);
}

.drawer {
  width: min(520px, 100vw);
  height: 100vh;
  padding: 18px;
  overflow-y: auto;
}

.dialog,
.confirm-dialog {
  align-self: center;
  margin: auto;
  width: min(620px, calc(100vw - 28px));
  border-radius: 8px;
  padding: 18px;
}

.confirm-dialog {
  width: min(420px, calc(100vw - 28px));
}

.drawer-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin-bottom: 16px;
}

.drawer-head h3 {
  margin: 0;
}

.icon-btn {
  width: 30px;
  padding: 0;
  border-color: #cbd5e1;
  color: #334155;
  background: #ffffff;
}

.detail-list {
  display: grid;
  grid-template-columns: 120px minmax(0, 1fr);
  gap: 10px 12px;
}

.detail-list dt {
  color: #64748b;
}

.detail-list dd {
  margin: 0;
  color: #0f172a;
}

.form-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.form-grid label {
  display: flex;
  flex-direction: column;
  gap: 6px;
  color: #334155;
  font-size: 13px;
}

.form-grid label:last-child {
  grid-column: 1 / -1;
}

.dialog-actions {
  justify-content: flex-end;
  margin-top: 16px;
}

.form-error {
  margin: 10px 0 0;
  color: #dc2626;
  font-size: 13px;
}

.confirm-dialog p {
  color: #475569;
}

.confirm-dialog textarea {
  width: 100%;
}

@media (max-width: 900px) {
  .summary-grid,
  .rule-brief,
  .form-grid,
  .role-layer-grid,
  .permission-notes {
    grid-template-columns: 1fr;
  }

  .role-layer-board {
    min-width: 0;
  }

  .role-layer {
    padding-top: 18px;
  }

  .role-layer-title {
    position: static;
    margin-bottom: 8px;
  }

  .role-layer::before,
  .role-layer-grid::before,
  .role-layer-grid::after,
  .role-node::before {
    display: none;
  }

  .toolbar,
  .filters {
    flex-direction: column;
  }
}
</style>

<style scoped>.admin-pagination{display:flex;align-items:center;gap:12px;justify-content:flex-end;margin-top:14px;font-size:13px}.notice{background:#eff6ff;color:#1d4ed8;padding:10px;border:1px solid #bfdbfe;border-radius:5px}.note{font-size:13px;line-height:1.7;color:#64748b}.reason-field{display:flex;flex-direction:column;margin-top:12px;gap:6px}.reason-field textarea{border:1px solid #cbd5e1;min-height:60px}.confirm-field{display:flex;align-items:center;gap:8px;margin:12px 0;font-size:13px}.detail-list pre{white-space:pre-wrap;word-break:break-word;font-size:12px;max-height:350px;overflow:auto}.drawer{max-width:1000px;width:90vw}.filters{flex-wrap:wrap}.operation-col{white-space:nowrap!important;min-width:190px}.operation-col button{margin-right:7px}button:disabled{opacity:.45;cursor:not-allowed}.form-grid input,.form-grid select,.form-grid textarea{color:#1e293b;background:white}.module-page{font-size:14px}</style>

<style scoped>
.four-page{gap:12px}.four-page>.panel:first-child{padding:14px 16px}.four-page .section-head{margin-bottom:0}.four-page .section-head p{margin:5px 0;font-size:13px;line-height:1.6}.four-page .note{margin:6px 0}.four-page .brief-card{padding:10px 12px;margin-top:8px}.four-page .brief-card p{margin:5px 0 0}.four-page table{table-layout:auto;min-width:1080px}.four-page th,.four-page td{padding:12px 10px;max-width:240px;overflow-wrap:anywhere;vertical-align:middle}.four-page th{text-align:left;white-space:nowrap}.four-page .operation-col{min-width:240px}.four-page .link-btn{display:inline-flex;align-items:center;margin:0 10px 0 0;padding:0;height:28px;background:transparent;border:0;color:#2563eb;font-size:13px}.four-page .link-btn.danger{color:#dc2626;background:transparent}.four-page .source-name{text-align:left;white-space:normal;height:auto;line-height:1.6}.row-more{display:inline-block;position:relative;color:#2563eb;font-size:13px;cursor:pointer}.row-more summary{list-style:none}.row-more summary::after{content:' ▾'}.more-menu{display:flex;flex-direction:column;gap:3px;min-width:120px;position:absolute;right:0;bottom:100%;background:#fff;border:1px solid #cbd5e1;border-radius:6px;padding:8px;box-shadow:0 4px 12px #0f172a22;z-index:3}.more-menu .link-btn{width:100%;white-space:nowrap}.drawer .trial-table{max-height:350px;overflow:auto}.drawer .detail-list dd{min-width:0;overflow-wrap:anywhere}.drawer .detail-list pre{max-height:220px}.modal-mask:has(.drawer){z-index:2100}.overlap-warning{background:#fffbeb;color:#92400e;padding:10px;font-size:13px}.four-page .table-wrap{overflow:auto}.four-page .drawer .icon-btn{width:auto;padding:0 10px}.four-page .confirm-dialog{min-width:0;max-width:90vw}.four-page .filters{align-items:center}.four-page .dialog{max-height:90vh;overflow:auto}.row-more:focus-within summary{outline-color:#60a5fa}
</style>

<style scoped>.four-page td:first-child,.four-page th:first-child{min-width:140px}.four-page td:nth-child(2),.four-page th:nth-child(2){min-width:110px}.four-page td:nth-child(4){min-width:150px}.four-page td{white-space:normal}.four-page .operation-col{white-space:nowrap}.four-page .table-hint{font-size:12px;color:#64748b;margin:0 0 8px}.four-page .brief-card{min-height:0}.four-page .section-actions{display:flex;gap:8px;flex-wrap:wrap}.four-page .section-head{display:flex;justify-content:space-between;gap:12px}.four-page .section-actions button:not(:first-child){white-space:nowrap}.four-page .drawer .icon-btn{width:auto;min-width:54px}.four-page .dialog .icon-btn{width:auto;min-width:54px}
</style>
<style scoped>.row-more[open]{vertical-align:top}.row-more[open] .more-menu{position:static;margin-top:6px;min-width:120px}.row-more[open] summary{margin-bottom:4px}.four-page .operation-col .row-more{vertical-align:middle}</style>
<style scoped>.four-page .status-tag{white-space:nowrap;display:inline-block}.four-page td:has(.status-tag){min-width:76px}.four-page .source-name{min-width:125px}</style>

