const modules={admin:'平台访问',account:'开发服务账个服务',model:'模型与参数',risk:'风险策略',data:'数据管理','workorder-rule':'工单策略',role:'角色权限',user:'服务授权',audit:'审计日志',system:'系统监控',business:'业务查看',dynamic:'动态分析',profile:'服务画像',workorder:'工单管理'}
const actions={access:'访问后台',dashboard:'管理概览',view:'查看',edit:'编辑',create:'新增',delete:'删除',run:'执行分析',import:'导入',export:'导出',source:'数据源配置',sync:'连接与同步',assign:'分配授权',retry:'重新检查',monitor:'监控查看',feedback:'运维反馈',approve:'审核'}
export const permissionModule=p=>modules[p.split(':')[0]]||'其他权限'
export const permissionAction=p=>actions[p.split(':')[1]]||p.split(':')[1]||p
export const permissionName=p=>`${permissionModule(p)} · ${permissionAction(p)}`
export function permissionGroups(permissions=[]){const groups=new Map();for(const code of permissions){const name=permissionModule(code);if(!groups.has(name))groups.set(name,[]);groups.get(name).push(code)}return [...groups].map(([name,permissions])=>({name,permissions}))}
