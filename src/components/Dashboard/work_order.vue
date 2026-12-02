<template>
  <div class="work-order-container" title="按工单优先级统计关键与常规任务，点击业务类型查看详情。">
    <div class="home-order-table-scroll"><table class="order-table">
      <!-- 关键工单区域 -->
      <tr>
        <td rowspan="4" class="category-cell">
          <div class="category-content">
            <svg class="icon" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
              <path d="M12 2L4 7l8 5 8-5-8-5z" fill="#409EFF" />
              <path d="M4 12l8 5 8-5M4 17l8 5 8-5" stroke="#FFFFFF" stroke-width="1.5" stroke-linecap="round" />
            </svg>
            <span>关键工单</span>
          </div>
        </td>
        <td class="type-cell home-drill" role="link" tabindex="0" title="查看该业务类型的全部工单（不限业务优先级）" @click="openType($event.target.textContent)" @keydown.enter="openType($event.target.textContent)">部署</td>
        <td class="count-cell">{{ highPressure.newInstall }}</td>
        <td rowspan="2" class="progress-cell">
          <div class="progress-item">
            <span>已推荐</span>
            <div class="progress-bar">
              <div class="progress" :style="{ width: highPressure.recommendedProgress + '%' }"></div>
            </div>
          </div>
        </td>
      </tr>
      <tr>
        <td class="type-cell home-drill" role="link" tabindex="0" title="查看该业务类型的全部工单（不限业务优先级）" @click="openType($event.target.textContent)" @keydown.enter="openType($event.target.textContent)">扩容</td>
        <td class="count-cell">{{ highPressure.capacityIncrease }}</td>
      </tr>
      <tr>
        <td class="type-cell home-drill" role="link" tabindex="0" title="查看该业务类型的全部工单（不限业务优先级）" @click="openType($event.target.textContent)" @keydown.enter="openType($event.target.textContent)">下线</td>
        <td class="count-cell">{{ highPressure.accountCancellation }}</td>
        <td rowspan="2" class="progress-cell">
          <div class="progress-item">
            <span>待派单</span>
            <div class="progress-bar">
              <div class="progress" :style="{ width: highPressure.surveyProgress + '%' }"></div>
            </div>
          </div>
        </td>
      </tr>
      <tr>
        <td class="type-cell home-drill" role="link" tabindex="0" title="查看该业务类型的全部工单（不限业务优先级）" @click="openType($event.target.textContent)" @keydown.enter="openType($event.target.textContent)">迁移</td>
        <td class="count-cell">{{ highPressure.temporaryResource }}</td>
      </tr>

      <!-- 常规工单区域 -->
      <tr>
        <td rowspan="4" class="category-cell">
          <div class="category-content">
            <svg class="icon" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
              <path d="M12 2L4 7l8 5 8-5-8-5z" fill="#67C23A" />
              <path d="M4 12l8 5 8-5M4 17l8 5 8-5" stroke="#FFFFFF" stroke-width="1.5" stroke-linecap="round" />
            </svg>
            <span>常规工单</span>
          </div>
        </td>
        <td class="type-cell home-drill" role="link" tabindex="0" title="查看该业务类型的全部工单（不限业务优先级）" @click="openType($event.target.textContent)" @keydown.enter="openType($event.target.textContent)">部署</td>
        <td class="count-cell">{{ lowPressure.newInstall }}</td>
        <td rowspan="2" class="progress-cell">
          <div class="progress-item">
            <span>已推荐</span>
            <div class="progress-bar">
              <div class="progress" :style="{ width: lowPressure.recommendedProgress + '%' }"></div>
            </div>
          </div>
        </td>
      </tr>
      <tr>
        <td class="type-cell home-drill" role="link" tabindex="0" title="查看该业务类型的全部工单（不限业务优先级）" @click="openType($event.target.textContent)" @keydown.enter="openType($event.target.textContent)">扩容</td>
        <td class="count-cell">{{ lowPressure.capacityIncrease }}</td>
      </tr>
      <tr>
        <td class="type-cell home-drill" role="link" tabindex="0" title="查看该业务类型的全部工单（不限业务优先级）" @click="openType($event.target.textContent)" @keydown.enter="openType($event.target.textContent)">下线</td>
        <td class="count-cell">{{ lowPressure.accountCancellation }}</td>
        <td rowspan="2" class="progress-cell">
          <div class="progress-item">
            <span>待派单</span>
            <div class="progress-bar">
              <div class="progress" :style="{ width: lowPressure.surveyProgress + '%' }"></div>
            </div>
          </div>
        </td>
      </tr>
      <tr>
        <td class="type-cell home-drill" role="link" tabindex="0" title="查看该业务类型的全部工单（不限业务优先级）" @click="openType($event.target.textContent)" @keydown.enter="openType($event.target.textContent)">迁移</td>
        <td class="count-cell">{{ lowPressure.temporaryResource }}</td>
      </tr>
    </table></div>
    <div class="home-order-status"><button title="查看全部工单" @click="nav.orders()">全部 {{ totalOrders }}</button><button v-for="state in ['待派单','处理中','已闭环','已超时']" :key="state" @click="nav.orders({status:state})">{{ state }} {{ statusCount(state) }}</button></div>
  </div>
</template>

<script>
import {computed} from 'vue'
import {useOverviewNavigation} from '@/composables/useOverviewNavigation'
import {backend} from '@/services/platform'
export default {
 name:'WorkOrderTable',
 setup(){const nav=useOverviewNavigation(),orders=computed(()=>backend.pages.workorder?.orders||[]);
 const summarize=group=>backend.pages.workorder?.groups?.[group]||{newInstall:0,capacityIncrease:0,accountCancellation:0,temporaryResource:0,recommendedProgress:0,surveyProgress:0};
 return {nav,orders,totalOrders:computed(()=>backend.pages.workorder?.totalOrders||0),statusCount:state=>backend.pages.workorder?.statusDist?.find(r=>r.name===state)?.value||0,openType:type=>nav.orders({businessType:type.trim()}),highPressure:computed(()=>summarize('关键')),lowPressure:computed(()=>summarize('常规'))}
 }
}
</script>

<style scoped>

.order-table {
  width: 100%;
  border-collapse: collapse;
  table-layout: fixed;
}

/* 全局居中对齐 */
.order-table td {
  padding: 4px 6px;
  vertical-align: middle;
  text-align: center;
  border: none;
}

/* 第一列：分类列 */
.category-cell {
  width: 18%;
  color: #fff;
}

.category-content {
  white-space: nowrap;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  font-weight: bold;
  font-size: 12px;
}

.icon {
  width: 16px;
  height: 16px;
  flex-shrink: 0;
}

/* 第二列：类型列 */
.type-cell {
  width: 24%;
  color: #e0e0e0;
  font-size: 13px;
}

/* 第三列：数量列 */
.count-cell {
  width: 18%;
  color: #fff;
  font-weight: bold;
  font-size: 13px;
}

/* 第四列：进度列 */
.progress-cell {
  width: 40%;
  padding: 3px 6px;
  /* 取消进度列整体居中，为文字左对齐留空间 */
  text-align: left;
}

.progress-item {
  display: flex;
  flex-direction: column;
  align-items: flex-start; /* 进度条区域左对齐 */
  gap: 2px;
  width: 100%;
}

/* 已推荐/待派单文字左居中（水平左对齐+垂直居中） */
.progress-item span {
  color: #e0e0e0;
  font-size: 13px;
  width: 100%;
  text-align: left; /* 左对齐 */
  line-height: 1; /* 确保垂直居中 */
}

.progress-bar {
  height: 5px;
  background-color: #fff;
  border-radius: 2px;
  overflow: hidden;
  width: 100%;
}

.progress {
  height: 100%;
  border-radius: 2px;
  transition: width 0.3s ease;
}

/* 进度条颜色区分 */
.order-table tr:nth-child(-n+4) .progress {
  background-color: #40c9ff;
}

.order-table tr:nth-child(n+5) .progress {
  background-color: #67C23A;
}

/* 分隔线 */
.order-table tr:nth-child(4) td {
  border-bottom: 1px solid rgba(15, 43, 72, 0.5);
}
</style>
