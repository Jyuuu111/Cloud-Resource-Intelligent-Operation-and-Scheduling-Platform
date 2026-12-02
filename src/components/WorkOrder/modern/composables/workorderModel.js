import {api,mutate} from '@/services/platform'

export const steps = ['工单生成', '已分配', '运维处理中', '待反馈', '待审核', '已完成']
export function stepIndex(status) {
  return ({ 待派单: 0, 已分配: 1, 处理中: 2, 已超时: 2, 待反馈: 3, 已退回: 3, 待审核: 4, 已完成: 5, 已闭环: 5 })[status] ?? -1
}
export function actionsFor(status) {
  return ({ 待派单: ['assign'], 已分配: ['start'], 处理中: ['feedback'], 已超时: ['feedback'], 待反馈: ['feedback'], 已退回: ['feedback'], 待审核: ['approve', 'return'] })[status] || []
}
export function validateFeedback(form, submit = false) {
  if (form.load !== '' && form.load != null && (!Number.isFinite(Number(form.load)) || Number(form.load) <= 0 || Number(form.load) > 100000)) return '实际资源负载须为大于 0 且不超过 100000 的数值'
  if (!submit) return ''
  if (!['A', 'B', 'C', 'ABC'].includes(form.node)) return '请选择实际接入节点归属'
  for (const [key, label] of [['artifactState', '部署工件状态'], ['loadType', '服务负载类型'], ['load', '实际资源负载'], ['controlled', '是否纳管'], ['adjustable', '是否可调'], ['worker', '实施人员'], ['time', '反馈时间'], ['result', '实施结果']]) {
    if (form[key] === '' || form[key] == null || !String(form[key]).trim()) return `请填写${label}`
  }
  if (!Number.isFinite(new Date(form.time).getTime()) || new Date(form.time).getTime() > Date.now()) return '反馈时间须为有效时间，且不能晚于当前时间'
  if (form.result === '异常' && !form.reason?.trim()) return '请填写实施异常原因'
  return ''
}
export function loadLocal(order){return {...order}}
export async function persistLocal(order,action,payload={}){if(['save','feedback'].includes(action)){const error=validateFeedback(payload.feedback||{},action==='feedback');if(error)throw new Error(error)}await mutate('/orders/action',{id:order.id,action,payload});return (await api('/v2/orders/'+encodeURIComponent(order.id))).item}

// 本地演示统计与列表共用同一批工单，避免状态流转后统计滞后。
export function summarizeSnapshot(snapshot) {
  const orders = snapshot.orders
  if(snapshot.paging)return snapshot
  const count = statuses => orders.filter(order => statuses.includes(order.status)).length
  const statuses = [...new Set(orders.map(order => order.status))]
  return {
    ...snapshot,
    statusDist: statuses.map(name => ({ name, value: count([name]) })),
    summary: [
      { label: '工单总数', value: orders.length, unit: '单', tone: 'cyan', icon: 'tasks', hint: '当前演示工单' },
      { label: '待分配', value: count(['待派单']), unit: '单', tone: 'blue', icon: 'plus', hint: '等待分配负责人' },
      { label: '处理中', value: count(['已分配','处理中','已超时','待反馈','待审核','已退回']), unit: '单', tone: 'blue', icon: 'tasks', hint: '包含运维处理及审核' },
      { label: '已完成', value: count(['已完成','已闭环']), unit: '单', tone: 'ok', icon: 'check', hint: '已完成及历史闭环' }
    ]
  }
}
