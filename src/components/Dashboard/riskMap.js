// Use the authoritative grade on the same scoped records as the analysis page.
// Do not grade a second time after resampling, or count line records as clusters.
export function summarizeZoneRisk(records) {
  const zones = new Map()
  for (const row of records) {
    if (row.kind !== 'cluster') continue
    const key = JSON.stringify([row.domain, row.campus, row.region])
    if (!zones.has(key)) zones.set(key, {domain:row.domain, campus:row.campus, zone:row.region, total:0, lowRisk:0, mediumRisk:0, highRisk:0, unknownRisk:0})
    const item = zones.get(key)
    item.total++
    item[({'轻度':'lowRisk', '中度':'mediumRisk', '严重':'highRisk'})[row.risk] || 'unknownRisk']++
  }
  return [...zones.values()]
}

