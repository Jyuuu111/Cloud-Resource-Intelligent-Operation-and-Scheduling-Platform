export const managementGroups = [
  { key: 'protect', name: '重点保障群体', hint: '关键服务画像，供保障关注与复核', tone: 'protect' },
  { key: 'adjustable', name: '可调候选群体', hint: '弹性任务画像，执行前仍需运维确认', tone: 'adjustable' },
  { key: 'review', name: '待人工复核画像', hint: '待校验、缺采样或档案标识待核对', tone: 'review' }
]
const finite = value => typeof value === 'number' && Number.isFinite(value)
export function completeSamples(row) { return Array.isArray(row.series96) && row.series96.length === 96 && row.series96.every(finite) }
export function reviewReasons(row) {
  const reasons = [], features = row.features || {}
  if (!['已确认', '已修正'].includes(row.checkStatus)) reasons.push('画像尚未人工校验')
  if (!['关键服务', '弹性任务', '常规服务'].includes(row.currentType)) reasons.push('资源负载类别待识别')
  if (!['avg', 'max', 'cv', 'valleyRatio'].every(key => finite(features[key]))) reasons.push('资源负载特征不完整')
  if (!completeSamples(row)) reasons.push('典型日96点采样不完整')
  if (row.currentType === '关键服务' && (row.continuityRequired ?? row.attributes?.continuityRequired) !== true) reasons.push('敏感类别与连续运行标识待核对')
  if (row.currentType === '弹性任务' && row.adjustable !== true) reasons.push('可调类别与可调标识待核对')
  if (row.placementMode === '单节点' && !['A', 'B', 'C'].includes(row.verifiedNode)) reasons.push('单节点服务节点归属待校核')
  return reasons
}
export function matchesGroup(row, group) {
  if (group === 'protect') return row.currentType === '关键服务'
  if (group === 'adjustable') return row.currentType === '弹性任务'
  if (group === 'review') return reviewReasons(row).length > 0
  return true
}
