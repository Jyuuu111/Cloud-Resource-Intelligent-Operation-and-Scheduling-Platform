// Frontend preview only: matches the existing 15-minute rule semantics.
export function trialRule(rule, records) {
 const lo=Number(rule['下限(%)']), hi=Number(rule['上限(%)']), hours=Number(rule['持续时长(h)'])
 return records.filter(r=>rule['适用区域']==='全部'||String(rule['适用区域']).replace(/，/g,',').split(',').map(s=>s.trim()).includes(r.region)).map(r=>{
  let total=0,run=0,longest=0,valid=0
  for(const sample of r.samples||[]){const value=sample.balance;const hit=Number.isFinite(value)&&value>=lo&&value<hi;if(Number.isFinite(value))valid++;total+=Number(hit);run=hit?run+1:0;longest=Math.max(longest,run)}
  const duration=(rule['统计方式']==='累计'?total:longest)*.25
  return {id:r.id,name:r.kind==='pool'?r.poolName:r.clusterName,kind:r.kind==='pool'?'资源池':'集群',region:r.region,duration,level:rule['风险等级'],valid,hit:valid>0&&duration>=hours}
 }).filter(r=>r.hit)
}
export function validateRule(form,rows,id){
 const lo=Number(form['下限(%)']),hi=Number(form['上限(%)']),h=Number(form['持续时长(h)'])
 if(![lo,hi,h].every(Number.isFinite)||!(lo>=0&&lo<hi&&hi<=100.001))return '阈值须满足 0 ≤ 下限 < 上限 ≤ 100.001；上界不包含。'
 if(h<.25||h>24||!Number.isInteger(h*4))return '时长须为 0.25–24 小时，并按 15 分钟递增。'
 const regions=r=>String(r).replace(/，/g,',').split(',').map(x=>x.trim())
 const duplicates=rows.filter(r=>r.id!==id&&r['统计方式']===form['统计方式']&&Number(r['下限(%)'])===lo&&Number(r['上限(%)'])===hi&&Number(r['持续时长(h)'])===h&&(r['适用区域']==='全部'||form['适用区域']==='全部'||regions(r['适用区域']).some(x=>regions(form['适用区域']).includes(x))))
 return duplicates.length?'存在相同范围、时间条件及适用区域的规则，请编辑已有规则，避免重复或冲突。':''
}
export function overlappingRules(form,rows,id){return rows.filter(r=>r.id!==id&&r['状态']==='启用'&&Number(r['下限(%)'])<Number(form['上限(%)'])&&Number(form['下限(%)'])<Number(r['上限(%)']))}
export function sourceStates(row){
 const logs=row.logs||[],connection=[...logs].reverse().find(l=>l.action==='测试连接'||l.action==='立即同步'),sync=[...logs].reverse().find(l=>l.action==='立即同步')
 return {connection:connection?(connection.status==='失败'?'连接失败':'本地连接可用'):(row['类型']==='外部接口（未接入）'?'未接入':'尚未测试'),sync:row['状态']==='停用'?'已暂停':sync?.status||'暂无同步记录',quality:!Number.isFinite(parseFloat(row['缺失率']))||!Number.isFinite(parseFloat(row['重复率']))?'待检查':parseFloat(row['缺失率'])>0||parseFloat(row['重复率'])>0?'存在质量问题':'当前检查无缺失/重复'}
}
