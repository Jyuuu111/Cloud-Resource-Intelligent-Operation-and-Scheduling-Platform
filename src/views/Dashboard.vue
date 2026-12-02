<template>
  <header>
    <TopNav />
  </header>

  <main class="main-container home-overview" aria-label="首页读取后端统一仿真数据。点击带箭头标题或高亮区域进入业务明细。">
    <!-- 左侧栏 -->
    <div class="left-column">
      <div class="left-section section-top">
        <div class="sub-top tech-title">
          <div class="title-content">
            <span class="title-icon">📊</span>
            <span class="title-text home-drill" role="link" tabindex="0" title="点击查看集群类别分析详情" @click="nav.go('/balance')" @keydown.enter="nav.go('/balance')">集群类别分析<small class="home-link-arrow"> ↗</small></span>
          </div>
        </div>
        <div class="sub-bottom">

            <BarChart />

        </div>
      </div>
      <div class="left-section section-middle">
        <div class="sub-top tech-title">
          <div class="title-content">
            <span class="title-icon">📈</span>
            <span class="title-text home-drill" role="link" tabindex="0" title="点击查看业务类别明细详情" @click="nav.go('/profile',{view:'category'})" @keydown.enter="nav.go('/profile',{view:'category'})">业务类别明细<small class="home-link-arrow"> ↗</small></span>
          </div>
        </div>
        <div class="sub-bottom">
            <placement_method />
        </div>
      </div>
      <div class="left-section section-bottom">
        <div class="sub-top tech-title">
          <div class="title-content">
            <span class="title-icon">🔍</span>
            <span class="title-text home-drill" role="link" tabindex="0" title="点击查看负载偏斜趋势预测详情" @click="nav.go('/balance')" @keydown.enter="nav.go('/balance')">负载偏斜趋势预测<small class="home-link-arrow"> ↗</small></span>
          </div>
        </div>
        <div class="sub-bottom">

            <RiskTrendChart />
        </div>
      </div>
    </div>

    <span class="home-demo-note">后端仿真总览</span>
    <!-- 中间栏 -->
    <div class="center-column">
      <div class="center-top">
        <StatsPanel />
      </div>
      <AiInsight class="home-ai-brief" scene="briefing" title="管理简报" description="关联集群风险与工单进度，生成重点关注事项；按需分析，结果保存到后台。" />
      <div class="center-bottom">
        <ResourceTopology @zone-click="onZone" />
      </div>
    </div>

    <!-- 右侧栏 -->
    <div class="right-column">
      <div class="right-section section-top">
        <div class="sub-top tech-title">
          <div class="title-content">
            <span class="title-icon">◈</span>
            <span class="title-text">资源概览</span>
          </div>
        </div>
        <div class="sub-bottom">

            <DashboardChart />

        </div>
      </div>
      <div class="right-section section-middle">
        <div class="sub-top tech-title">
          <div class="title-content">
            <span class="title-icon">⚠️</span>
            <span class="title-text home-drill" role="link" tabindex="0" title="点击查看工单信息详情" @click="nav.orders()" @keydown.enter="nav.orders()">工单信息<small class="home-link-arrow"> ↗</small></span>
          </div>
        </div>
        <div class="sub-bottom">
            <work_order />
        </div>
      </div>
      <div class="right-section section-bottom">
        <div class="sub-top tech-title">
          <div class="title-content">
            <span class="title-icon">⚙️</span>
            <span class="title-text home-drill" role="link" tabindex="0" title="点击查看预警概览详情" @click="nav.risk()" @keydown.enter="nav.risk()">预警概览<small class="home-link-arrow"> ↗</small></span>
          </div>
        </div>
        <div class="sub-bottom">

            <ResourceProgress />

        </div>
      </div>
    </div>
  </main>
</template>

<script setup>
import TopNav from '@/components/TopNav.vue'
import AiInsight from '@/components/ai/AiInsight.vue'
import BarChart from '@/components/Dashboard/BarChart.vue'
import DashboardChart from '@/components/Dashboard/DashboardChart.vue'
import RiskTrendChart from '@/components/Dashboard/RiskTrendChart.vue'
import ResourceProgress from '@/components/Dashboard/ResourceProgress.vue'
import ResourceTopology from '@/components/Dashboard/ResourceTopology.vue'
import StatsPanel from '@/components/Dashboard/StatsPanel.vue'
import placement_method from '@/components/Dashboard/placement_method.vue'
import work_order from '@/components/Dashboard/work_order.vue'
import {useOverviewNavigation} from '@/composables/useOverviewNavigation'
const nav=useOverviewNavigation()
function onZone(event){nav.go('/balance',{domain:'演示域',campus:event.campus?.name||'',region:event.zone?.name||'',riskLevel:event.riskLevel||''})}
</script>

<style scoped>
.main-container {
  display: flex;
  margin-top: 16px;
  height: calc(100vh - 138px);
  width: 100%;
}

.left-column {
  flex: 2.8;
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
  padding-left: 27px;
}

.center-column {
  flex: 5;
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
  padding: 0 10px;
}

.center-top {
  flex: 1;
  margin: 5px 0;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.center-bottom {
  flex: 9;
  margin: 5px 0;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.right-column {
  flex: 2.8;
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
  padding-right: 27px;
}

/* 左侧栏三个部分样式 */
.left-section {
  flex: 1;
  display: flex;
  flex-direction: column;
  margin: 5px 0;
  border-radius: 8px;
  overflow: hidden;
}

/* 右侧栏三个部分样式 */
.right-section {
  flex: 1;
  display: flex;
  flex-direction: column;
  margin: 5px 0;
  border-radius: 8px;
  overflow: hidden;
}

/* 子模块样式 */
.sub-top {
  flex: 1.5;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: bold;
}

.sub-bottom {
  flex: 8.5;
  display: flex;
  align-items: center;
  justify-content: center;
  background-color: #1a274a;
}


/* 修改科技感标题样式 - 减少背景突出效果 */
.tech-title {
  position: relative;
  overflow: hidden;
}

.tech-title::before {
  content: "";
  position: absolute;
  top: 0;
  left: -100%;
  width: 100%;
  height: 100%;
  background: linear-gradient(90deg, transparent, rgba(0, 200, 255, 0.2), transparent);
  transition: left 0.5s;
}

.tech-title:hover::before {
  left: 100%;
}

.title-content {
  display: flex;
  align-items: center;
  justify-content: flex-start;
  width: 100%;
  height: 100%;
  color: #00f7ff;
  font-weight: bold;
  font-size: 1.1rem;
  letter-spacing: 1px;
  text-transform: uppercase;
  padding-left: 20px;
}

.title-icon {
  margin-right: 10px;
  font-size: 1.2rem;
  animation: pulse 2s infinite;
}

@keyframes pulse {
  0% { transform: scale(1); }
  50% { transform: scale(1.2); }
  100% { transform: scale(1); }
}

.title-text {
  text-shadow: 0 0 5px rgba(0, 247, 255, 0.7);
  position: relative;
}

.title-text::after {
  content: "";
  position: absolute;
  bottom: -2px;
  left: 0;
  width: 100%;
  height: 2px;
  background: linear-gradient(90deg, transparent, #00f7ff, transparent);
}

</style>
<style src="../components/Dashboard/overview-links.css"></style>
<style scoped>
.home-overview{min-height:710px;max-height:980px}.center-column{gap:10px;min-width:0}.center-top{flex:0 0 96px;margin:5px 0 0;min-height:96px}.center-bottom{flex:1;min-height:410px;margin:0 0 5px;align-items:stretch}.home-ai-brief{margin:0}.center-column :deep(.stats-content){padding:14px 16px}.center-column :deep(.stats-number){margin:0;font-size:31px}.center-column :deep(.stats-label){font-size:12px;letter-spacing:0}.center-column :deep(.stats-container){padding:0;gap:9px}
@media(max-width:1000px){.home-overview{flex-wrap:wrap;height:auto;max-height:none;gap:16px;padding:0 14px;box-sizing:border-box}.center-column{order:-1;flex:1 0 100%;padding:0}.center-bottom{min-height:430px}.left-column,.right-column{flex:1 1 45%;padding:0;min-height:720px}}
</style>
