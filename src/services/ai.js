async function request(path, body) {
  const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),100000)
  try {
    const response=await fetch('/api/ai'+path,{method:body===undefined?'GET':'POST',headers:{'Content-Type':'application/json','Accept':'application/json'},cache:'no-store',body:body===undefined?undefined:JSON.stringify(body),signal:controller.signal})
    if(response.status===401)throw new Error('登录已过期，请重新登录后读取智能分析')
    const raw=await response.text()
    let data
    try {data=JSON.parse(raw)} catch {
      if(response.status===404)throw new Error('智能分析接口不存在，请检查后端服务版本')
      if(response.status>=500)throw new Error('智能分析服务暂不可用，请稍后重新读取')
      throw new Error('智能分析接口返回了异常页面，请检查后端服务及 /api 代理配置后重新读取')
    }
    if(!data||typeof data!=='object'||Array.isArray(data))throw new Error('智能分析响应格式异常，请稍后重新读取')
    if(!response.ok){const error=new Error(data.error||data.message||'智能分析请求失败');error.report=data.id?data:null;throw error}
    return data
  } catch(error){if(error.name==='AbortError')throw new Error('等待超时，可稍后重新读取已保存的结果');if(error instanceof TypeError)throw new Error('无法连接智能分析服务，请检查网络及后端服务');throw error}
  finally{clearTimeout(timer)}
}
export const latestReport=(scene,context)=>request('/reports/latest?'+new URLSearchParams({scene,...context}))
export const generateReport=(scene,context,force=false)=>request('/reports',{scene,...context,force})
