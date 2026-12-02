<template>
  <div class="gauge-dashboard-container">
    <!-- 高CPU需求服务占比 + 平均峰谷差率 + 综合资源负载率 仪表盘组合 -->
    <div class="key-metrics">
      <!-- 1. 高CPU需求服务占比 -->
      <div class="metric-card gauge-card">
        <div class="gauge-title">高CPU需求服务占比</div>
        <div class="gauge-container" ref="largeUserGauge"></div>
      </div>
      <!-- 2. 平均峰谷差率 -->
      <div class="metric-card gauge-card">
        <div class="gauge-title">平均峰谷差率</div>
        <div class="gauge-container" ref="peakValleyGauge"></div>
      </div>
      <!-- 3. 新增：综合资源负载率 -->
      <div class="metric-card gauge-card">
        <div class="gauge-title">综合资源负载率</div>
        <div class="gauge-container" ref="loadRateGauge"></div>
      </div>
    </div>
  </div>
</template>

<script>
// 引入ECharts核心库（确保已安装echarts：npm install echarts@5.x）
import * as echarts from 'echarts'
import { getProfileResourceMetrics } from '@/api/profile'

export default {
  name: 'ResourceGaugeDashboard',
  props:{profileData:{type:Object,default:null}},
  watch:{profileData:{deep:true,handler(d){if(d)this.updateGaugeData(d.largeResourceUserRatio,d.avgPeakValleyRate,d.comprehensiveLoadRate)}}},
  data() {
    return {
      // 核心数据（可根据业务需求动态修改）
      largeResourceUserRatio: 65,       // 高CPU需求服务占比
      avgPeakValleyRate: 25.0,       // 平均峰谷差率
      comprehensiveLoadRate: 78.0,   // 新增：综合资源负载率（理想值70-90%）
      // ECharts实例存储
      largeUserGauge: null,
      peakValleyGauge: null,
      loadRateGauge: null,           // 新增：综合资源负载率仪表盘实例
      resizeTimer: null
    }
  },
  mounted() {
    // 初始化仪表盘
    this.initGauges();
    // 从后端加载真实数据
    this.fetchMetrics();
    // 监听窗口缩放，保证仪表盘自适应
    window.addEventListener('resize', this.handleResize);
  },
  beforeUnmount() {
    // 销毁ECharts实例，防止内存泄漏
    if (this.largeUserGauge) {
      this.largeUserGauge.dispose();
      this.largeUserGauge = null;
    }
    if (this.peakValleyGauge) {
      this.peakValleyGauge.dispose();
      this.peakValleyGauge = null;
    }
    // 新增：销毁综合资源负载率仪表盘实例
    if (this.loadRateGauge) {
      this.loadRateGauge.dispose();
      this.loadRateGauge = null;
    }
    window.removeEventListener('resize', this.handleResize);
    if (this.resizeTimer) {
      clearTimeout(this.resizeTimer);
      this.resizeTimer = null;
    }
  },
  methods: {
    /**
     * 从后端获取算力指标数据并更新仪表盘
     */
    async fetchMetrics() {
      if(this.profileData){this.updateGaugeData(this.profileData.largeResourceUserRatio,this.profileData.avgPeakValleyRate,this.profileData.comprehensiveLoadRate);return}
      try {
        const res = await getProfileResourceMetrics();
        if (res.code === 0 && res.data) {
          this.updateGaugeData(
            res.data.largeResourceUserRatio,
            res.data.avgPeakValleyRate,
            res.data.comprehensiveLoadRate
          );
        }
      } catch (e) {
        console.error('获取算力指标数据失败:', e);
      }
    },

    /**
     * 初始化三个仪表盘图表
     */
    initGauges() {
      // 1. 初始化高CPU需求服务占比仪表盘
      this.largeUserGauge = echarts.init(this.$refs.largeUserGauge);
      const largeUserOption = this.getLargeUserGaugeOption();
      this.largeUserGauge.setOption(largeUserOption);

      // 2. 初始化平均峰谷差率仪表盘
      this.peakValleyGauge = echarts.init(this.$refs.peakValleyGauge);
      const peakValleyOption = this.getPeakValleyGaugeOption();
      this.peakValleyGauge.setOption(peakValleyOption);

      // 3. 新增：初始化综合资源负载率仪表盘
      this.loadRateGauge = echarts.init(this.$refs.loadRateGauge);
      const loadRateOption = this.getLoadRateGaugeOption();
      this.loadRateGauge.setOption(loadRateOption);
    },

    /**
     * 高CPU需求服务占比仪表盘配置项
     */
    getLargeUserGaugeOption() {
      return {
        series: [
          {
            type: 'gauge',
            radius: '100%',
            center: ['50%', '50%'],
            startAngle: 180,
            endAngle: 0,
            min: 0,
            max: 100,
            splitNumber: 10,
            axisLine: {
              lineStyle: {
                width: 6,
                color: [
                  [this.largeResourceUserRatio / 100, '#ff6b6b'],
                  [1, 'rgba(255,255,255,0.2)']
                ]
              }
            },
            pointer: {
              icon: 'path://M12.8,0.7l12,40.1H0.7L12.8,0.7z',
              length: '12%',
              width: 20,
              offsetCenter: [0, '-60%'],
              itemStyle: { color: '#ff6b6b' }
            },
            axisTick: {
              length: 12,
              lineStyle: { color: 'auto', width: 2 }
            },
            splitLine: {
              length: 20,
              lineStyle: { color: 'auto', width: 5 }
            },
            axisLabel: {
              color: '#fff',
              fontSize: 10,
              distance: -25,
              formatter: (value) => (value === 0 || value === 100 ? value : '')
            },
            title: {
              offsetCenter: [0, '20%'],
              fontSize: 12,
              color: '#fff'
            },
            detail: {
              fontSize: 24,
              offsetCenter: [0, '80%'],
              valueAnimation: true,
              formatter: '{value}%',
              color: '#fff',
              fontWeight: 'bold'
            },
            data: [{ value: this.largeResourceUserRatio, name: '高CPU需求服务' }]
          }
        ]
      };
    },

    /**
     * 平均峰谷差率仪表盘配置项
     */
    getPeakValleyGaugeOption() {
      return {
        series: [
          {
            type: 'gauge',
            radius: '100%',
            center: ['50%', '50%'],
            startAngle: 180,
            endAngle: 0,
            min: 0,
            max: 100,
            splitNumber: 10,
            axisLine: {
              lineStyle: {
                width: 6,
                color: [
                  [this.avgPeakValleyRate / 100, '#4ecdc4'],
                  [1, 'rgba(255,255,255,0.2)']
                ]
              }
            },
            pointer: {
              icon: 'path://M12.8,0.7l12,40.1H0.7L12.8,0.7z',
              length: '12%',
              width: 20,
              offsetCenter: [0, '-60%'],
              itemStyle: { color: '#4ecdc4' }
            },
            axisTick: {
              length: 12,
              lineStyle: { color: 'auto', width: 2 }
            },
            splitLine: {
              length: 20,
              lineStyle: { color: 'auto', width: 5 }
            },
            axisLabel: {
              color: '#fff',
              fontSize: 10,
              distance: -25,
              formatter: (value) => (value === 0 || value === 100 ? value : '')
            },
            title: {
              offsetCenter: [0, '20%'],
              fontSize: 12,
              color: '#fff'
            },
            detail: {
              fontSize: 24,
              offsetCenter: [0, '80%'],
              valueAnimation: true,
              formatter: '{value}%',
              color: '#fff',
              fontWeight: 'bold'
            },
            data: [{ value: this.avgPeakValleyRate, name: '峰谷差率' }]
          }
        ]
      };
    },

    /**
     * 新增：综合资源负载率仪表盘配置项
     * 资源负载率配色采用绿色系，体现"平稳/健康"的业务含义
     */
    getLoadRateGaugeOption() {
      return {
        series: [
          {
            type: 'gauge',
            radius: '100%',
            center: ['50%', '50%'],
            startAngle: 180,
            endAngle: 0,
            min: 0,
            max: 100,
            splitNumber: 10,
            axisLine: {
              lineStyle: {
                width: 6,
                color: [
                  [this.comprehensiveLoadRate / 100, '#69b169'], // 绿色系，区分其他两个维度
                  [1, 'rgba(255,255,255,0.2)']
                ]
              }
            },
            pointer: {
              icon: 'path://M12.8,0.7l12,40.1H0.7L12.8,0.7z',
              length: '12%',
              width: 20,
              offsetCenter: [0, '-60%'],
              itemStyle: { color: '#69b169' }
            },
            axisTick: {
              length: 12,
              lineStyle: { color: 'auto', width: 2 }
            },
            splitLine: {
              length: 20,
              lineStyle: { color: 'auto', width: 5 }
            },
            axisLabel: {
              color: '#fff',
              fontSize: 10,
              distance: -25,
              formatter: (value) => (value === 0 || value === 100 ? value : '')
            },
            title: {
              offsetCenter: [0, '20%'],
              fontSize: 12,
              color: '#fff'
            },
            detail: {
              fontSize: 24,
              offsetCenter: [0, '80%'],
              valueAnimation: true,
              formatter: '{value}%',
              color: '#fff',
              fontWeight: 'bold'
            },
            data: [{ value: this.comprehensiveLoadRate, name: '综合资源负载率' }]
          }
        ]
      };
    },

    /**
     * 窗口缩放时自适应调整仪表盘尺寸（新增综合资源负载率适配）
     */
    handleResize() {
      if (this.resizeTimer) {
        clearTimeout(this.resizeTimer);
      }
      this.resizeTimer = window.setTimeout(() => {
        this.$nextTick(() => {
          this.safeResizeGauge(this.largeUserGauge, this.$refs.largeUserGauge);
          this.safeResizeGauge(this.peakValleyGauge, this.$refs.peakValleyGauge);
          this.safeResizeGauge(this.loadRateGauge, this.$refs.loadRateGauge);
        });
      }, 80);
    },

    safeResizeGauge(chart, el) {
      if (!chart || !el || (chart.isDisposed && chart.isDisposed())) return;
      const rect = el.getBoundingClientRect();
      if (rect.width < 10 || rect.height < 10) return;
      try {
        chart.resize({
          width: Math.floor(rect.width),
          height: Math.floor(rect.height)
        });
      } catch (error) {
        console.warn('[ECharts gauge resize skipped]', error);
      }
    },

    /**
     * 对外暴露的更新数据方法（新增综合资源负载率参数）
     * @param {Number} largeRatio 高CPU需求服务占比
     * @param {Number} peakValleyRate 平均峰谷差率
     * @param {Number} loadRate 综合资源负载率
     */
    updateGaugeData(largeRatio, peakValleyRate, loadRate) {
      this.largeResourceUserRatio = largeRatio;
      this.avgPeakValleyRate = peakValleyRate;
      this.comprehensiveLoadRate = loadRate; // 新增：更新综合资源负载率
      // 重新设置配置项更新图表
      this.largeUserGauge?.setOption(this.getLargeUserGaugeOption());
      this.peakValleyGauge?.setOption(this.getPeakValleyGaugeOption());
      this.loadRateGauge?.setOption(this.getLoadRateGaugeOption()); // 新增：更新综合资源负载率图表
    }
  }
}
</script>

<style scoped>
/* 容器整体样式 */
.gauge-dashboard-container {
  width: 100%;
  height: 100%; /* 可根据父容器调整高度 */
  box-sizing: border-box;
  padding: 10px; /* 整体内边距，避免卡片贴边 */
}

/* 仪表盘网格容器（核心修改：3列均分 + 卡片间距） */
.key-metrics {
  display: grid;
  grid-template-columns: 1fr 1fr 1fr; /* 3列均分 */
  gap: 15px; /* 卡片之间的间距，视觉更美观 */
  height: 100%;
  min-height: 0;
}

/* 仪表盘卡片样式 - 新增统一科技感背景+边框 */
.metric-card.gauge-card {
  /* 统一的科技感渐变背景（无网格） */
  background: linear-gradient(135deg, rgba(0, 219, 255, 0.05) 0%, rgba(0, 100, 150, 0.1) 100%);
  /* 半透明科技蓝边框 */
  border: 1px solid rgba(0, 219, 255, 0.2);
  /* 统一圆角 */
  border-radius: 8px;
  /* 轻微发光阴影，增强科技感 */
  box-shadow: 0 0 15px rgba(0, 219, 255, 0.1);
  /* 内边距，避免内容贴边框 */
  padding: 15px 10px;
  /* 原有样式保留 */
  display: flex;
  flex-direction: column;
  justify-content: flex-start;
  align-items: center;
  transition: all 0.3s ease;
  min-height: 0;
  position: relative;
  overflow: hidden;
}

/* 卡片悬浮效果 - 增强科技感 */
.metric-card.gauge-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 4px 20px rgba(0, 219, 255, 0.2);
  border-color: rgba(0, 219, 255, 0.4); /* 悬浮时边框更明显 */
}

/* 仪表盘标题 */
.gauge-title {
  font-size: 14px;
  color: #a0d2ff;
  margin-bottom: 10px;
  text-align: center;
  font-weight: 500;
  text-shadow: 0 0 8px rgba(160, 210, 255, 0.3);
  position: relative;
  z-index: 1; /* 确保标题在背景上层 */
}

/* 仪表盘渲染容器（核心：必须设置高度） */
.gauge-container {
  width: 100%;
  height: 100%;
  min-height: 0;
  flex: 1;
  position: relative;
  z-index: 1; /* 确保仪表盘在背景上层 */
}
</style>