const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const root = path.resolve(__dirname, '..')
async function moduleFrom(relative) {
  const source = fs.readFileSync(path.join(root, relative), 'utf8')
  return import('data:text/javascript;base64,' + Buffer.from(source).toString('base64'))
}
async function main() {
  const {capacityTrial} = await moduleFrom('src/components/ServiceProfile/portrait/capacityTrial.js')
  const trial = capacityTrial({cpuSeries:Array(24).fill(8)}, 'expansion', {load:4,currentCapacity:8,targetRate:.75})
  assert.equal(trial.requiredCapacity,16)
  assert.equal(trial.recommendedCapacity,16)
  assert.throws(() => capacityTrial({cpuSeries:[null]}, 'expansion', {load:4,targetRate:.8}), /完整/)
  assert.throws(() => capacityTrial({}, 'new', {load:-1,targetRate:.8}), /新增 CPU/)
  const {summarizeZoneRisk} = await moduleFrom('src/components/Dashboard/riskMap.js')
  const summary=summarizeZoneRisk([{kind:'cluster',campus:'Demo',region:'A',risk:'严重'},{kind:'pool',campus:'Demo',region:'A',risk:'严重'},{kind:'cluster',campus:'Other',region:'A',risk:'轻度'}])
  assert.equal(summary.length,2);assert.equal(summary[0].total,1);assert.equal(summary[0].highRisk,1)
  const {latestReport}=await moduleFrom('src/services/ai.js')
  global.fetch=async()=>({status:200,ok:true,text:async()=>'<html>unexpected page</html>'})
  await assert.rejects(latestReport('briefing',{}),/异常页面/)
  // Exercise the actual service module: cursor pages, minimal mutations and reset.
  const source=fs.readFileSync(path.join(root,'src/services/platform.js'),'utf8').replace("import {reactive} from 'vue'",'const reactive=v=>v')
  const platform=await import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'))
  const calls=[];let revision=3
  global.fetch=async(url,options)=>{
    calls.push({url,options})
    if(options.method==='POST'){revision++;return {ok:true,json:async()=>({revision})}}
    const q=new URL(url,'http://localhost').searchParams,view=url.includes('view=baselib')?'baselib':url.split('/views/')[1].split('?')[0]
    return {ok:true,json:async()=>({revision,meta:{asOf:'2025-01-18'},authorization:{principalId:'demo',permissions:['data:view'],scope:{type:'ALL'}},catalog:{clusters:[],pools:[]},pages:{[view]:{records:[{id:'SV-1',serviceId:'SIM1',history:[]}],paging:{page:Number(q.get('page')),total:360,limit:10,nextCursor:'SV-10'}}}})}
  }
  await platform.refresh('baselib',{page:1,activate:true})
  await platform.refresh('baselib',{page:2})
  assert.equal(new URL(calls.at(-1).url,'http://localhost').searchParams.get('after'),'SV-10')
  await platform.saveUsers([{id:'SV-1',serviceId:'SIM1',serviceName:'edited',history:[]}])
  const write=calls.find(c=>c.options.method==='POST');assert.equal(write.options.headers['X-CloudScope-Response'],'minimal')
  assert.deepEqual(JSON.parse(write.options.body).deletedIds,[]);assert.equal(platform.backend.revision,4)
  assert(calls.every(c=>!c.url.includes('/bootstrap')))
  platform.resetPlatform();assert.deepEqual(platform.backend.pages,{});assert.equal(platform.backend.ready,false)
  // Telemetry line charts must remain ECharts series, independent of pool names.
  for (const filename of ['src/components/DynamicService/decision/chartOptions.js','src/components/DynamicService/LegacyAccuracyChart.vue']) {
    const source=fs.readFileSync(path.join(root,filename),'utf8')
    assert(!/type\s*:\s*['"]pool['"]/.test(source))
  }
  console.log('PASS: quota math, scope grouping, JSON failures, chart series, module reads, cursor paging, minimal mutations and session reset.')
}
main().catch(error=>{console.error(error);process.exitCode=1})
