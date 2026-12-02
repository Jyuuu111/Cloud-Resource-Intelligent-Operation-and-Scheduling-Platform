export function capacityTrial(detail, scenario, input) {
 const target=Number(input.targetRate),load=Number(input.load)
 if(!Number.isFinite(target)||target<.5||target>1)throw new Error('目标资源利用率须在 0.5–1 之间')
 if(!Number.isFinite(load)||load<=0)throw new Error('请输入大于 0 的新增 CPU 需求')
 const values=detail?.cpuSeries||[],observed=values.filter(Number.isFinite)
 if(scenario==='expansion'&&(observed.length!==24||values.length!==24))throw new Error('需要完整的 24 点 CPU 采样才能进行扩容试算')
 const existing=input.currentCapacity===''||input.currentCapacity==null?null:Number(input.currentCapacity)
 if(existing!==null&&(!Number.isFinite(existing)||existing<=0))throw new Error('现有配额须为空或大于 0')
 const base=scenario==='expansion'?Math.max(...observed):0,required=(base+load)/target
 const grades=[1,2,4,8,16,32,64,96,128,192,256,384,512,768,1024,1536,2048],rated=grades.find(v=>v>=required)
 return {recommendedCapacity:rated==null?null:Math.max(rated,existing||0),requiredCapacity:Math.round(required*100)/100,observedPeak:base,simulation:true,decision:rated==null?'超出演示配额档位，需人工设计':'合成数据试算，仅供运维复核',basis:`(${base.toFixed(2)} vCPU 历史峰值 + ${load} vCPU 新增需求) / ${(target*100).toFixed(0)}% 目标利用率`}
}
