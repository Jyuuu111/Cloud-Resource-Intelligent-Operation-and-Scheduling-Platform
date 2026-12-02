import {loadRecords} from '@/components/Baselib/node/model'
export const usageCategories=['在线推理','批量计算','数据处理','定时任务','通用服务']
// 独立的演示业务类别维度；不等同于敏感/可调等资源负载属性。
export function categoryUsers(){return loadRecords().map(r=>({...r,usageCategory:r.usageCategory||'未分类'}))}
