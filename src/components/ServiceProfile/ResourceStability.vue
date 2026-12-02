<template>
  <div class="stability-container">
    <div class="chart-card">
      <div class="chart-title">资源使用稳定性（波动系数）</div>
      <div class="chart-container" ref="lineChart"></div>
    
    </div>
  </div>
</template>

<script>
import { getProfileResourceStability } from '@/api/profile'

// 各服务类型折线配色（按顺序分配）
const SERIES_COLORS = ['#ff6b6b', '#4ecdc4', '#45b7d1', '#feca57', '#ff9ff3', '#54a0ff', '#5f27cd']

export default {
  name: 'ResourceStability',
  props:{profileData:{type:Object,default:null}},
  watch:{profileData:{deep:true,handler(d){if(d)this.renderChart(d.months,d.series)}}},
  data() {
    return {
      lineChart: null,
      resizeTimer: null,
      showAlert: false,
      currentTime: ''
    }
  },
  mounted() {
    this.initLineChart();
    if(this.profileData)this.renderChart(this.profileData.months,this.profileData.series);else this.fetchStabilityData();
    window.addEventListener('resize', this.handleResize);
    this.updateCurrentTime();
  },
  beforeUnmount() {
    if (this.lineChart) {
      this.lineChart.dispose();
    }
    window.removeEventListener('resize', this.handleResize);
    if (this.resizeTimer) {
      clearTimeout(this.resizeTimer);
      this.resizeTimer = null;
    }
  },
  methods: {
    /**
     * 从后端获取资源使用稳定性数据并更新图表
     */
    async fetchStabilityData() {
      try {
        const res = await getProfileResourceStability();
        if (res.code === 0 && res.data && res.data.series) {
          this.renderChart(res.data.months, res.data.series);
        }
      } catch (e) {
        console.error('获取资源使用稳定性数据失败:', e);
      }
    },

    initLineChart() {
      this.lineChart = this.$echarts.init(this.$refs.lineChart);
      this.renderChart();
    },

    /**
     * 渲染稳定性折线图（months/seriesMap 可选，未指定时使用默认数据）
     */
    renderChart(months, seriesMap) {
      if (!this.lineChart) return;

      const xAxisMonths = months || ['2025-06', '2025-07', '2025-08', '2025-09', '2025-10', '2025-11', '2025-12'];

      // 构建 series 数据
      let seriesDefs;
      if (seriesMap && Object.keys(seriesMap).length) {
        seriesDefs = Object.keys(seriesMap).map((name, index) => ({
          name,
          color: SERIES_COLORS[index % SERIES_COLORS.length],
          data: seriesMap[name].map(v => v==null?null:Number(v))
        }));
      } else {
        // 默认兜底数据
        const generateFluctuatingData = (base, trend, volatility) => {
          const data = [];
          let current = base;
          for (let i = 0; i < 7; i++) {
            current = base + trend * i + (Math.random() - 0.5) * volatility;
            current = Math.max(5, Math.min(55, current));
            data.push(parseFloat(current.toFixed(1)));
          }
          return data;
        };
        seriesDefs = [
          { name: 'API服务', color: '#ff6b6b', data: generateFluctuatingData(12, 3, 8) },
          { name: '批处理', color: '#4ecdc4', data: generateFluctuatingData(25, 2, 12) },
          { name: 'Web服务', color: '#45b7d1', data: generateFluctuatingData(18, 2, 10) },
          { name: '开发服务', color: '#feca57', data: generateFluctuatingData(8, 2, 6) },
          { name: '内部服务', color: '#ff9ff3', data: generateFluctuatingData(35, 2, 15) },
          { name: '边缘服务', color: '#54a0ff', data: generateFluctuatingData(28, 2, 12) }
        ];
      }

      // 十六进制颜色转 rgba
      const hexToRgba = (hex, alpha) => {
        const r = parseInt(hex.slice(1, 3), 16);
        const g = parseInt(hex.slice(3, 5), 16);
        const b = parseInt(hex.slice(5, 7), 16);
        return `rgba(${r}, ${g}, ${b}, ${alpha})`;
      };

      const series = seriesDefs.map(def => ({
        name: def.name,
        type: 'line',
        smooth: true,
        symbol: 'circle',
        symbolSize: 6,
        lineStyle: {
          width: 3,
          color: def.color
        },
        itemStyle: {
          color: def.color,
          borderWidth: 2,
          borderColor: '#fff'
        },
        areaStyle: {
          color: {
            type: 'linear',
            x: 0, y: 0, x2: 0, y2: 1,
            colorStops: [
              { offset: 0, color: hexToRgba(def.color, 0.3) },
              { offset: 1, color: hexToRgba(def.color, 0.05) }
            ]
          }
        },
        data: def.data
      }));

      const option = {
        tooltip: {
          trigger: 'axis',
          backgroundColor: 'rgba(0, 0, 0, 0.8)',
          borderColor: '#409EFF',
          borderWidth: 1,
          textStyle: {
            color: '#fff'
          },
          formatter: (params) => {
            let result = `<div style="font-weight: bold; margin-bottom: 5px;">${params[0].axisValue}</div>`;
            params.forEach(item => {
              result += `
                <div style="display: flex; align-items: center; margin: 2px 0;">
                  <span style="display: inline-block; width: 10px; height: 10px; background: ${item.color}; margin-right: 5px; border-radius: 2px;"></span>
                  <span style="flex: 1;">${item.seriesName}:</span>
                  <span style="font-weight: bold; margin-left: 10px;">${item.value}</span>
                </div>
              `;
            });
            return result;
          }
        },
        legend: {
          data: seriesDefs.map(d => d.name),
          top: 10,
          right: 10,
          textStyle: {
            color: '#fff',
            fontSize: 12
          },
          itemWidth: 12,
          itemHeight: 8,
          itemGap: 10
        },
        grid: {
          left: '8%',
          right: '5%',
          bottom: '15%',
          top: '18%',
          containLabel: true
        },
        xAxis: {
          type: 'category',
          boundaryGap: true,
          data: xAxisMonths,
          axisLine: {
            lineStyle: {
              color: 'rgba(255, 255, 255, 0.6)'
            }
          },
          axisLabel: {
            color: 'rgba(255, 255, 255, 0.8)',
            fontSize: 11,
            margin: 10,
            interval: 'auto',
            hideOverlap: true,
            formatter: value => /^\d{4}-\d{2}-\d{2}/.test(String(value)) ? String(value).slice(5, 10) : value
          },
          axisTick: {
            show: true,
            alignWithLabel: true,
            lineStyle: {
              color: 'rgba(255, 255, 255, 0.3)'
            }
          }
        },
        yAxis: {
          type: 'value',
          name: '波动系数',
          nameTextStyle: {
            color: 'rgba(255, 255, 255, 0.7)',
            fontSize: 12
          },
          min: 0,
          max: 60,
          interval: 10,
          axisLine: {
            show: true,
            lineStyle: {
              color: 'rgba(255, 255, 255, 0.6)'
            }
          },
          axisLabel: {
            color: 'rgba(255, 255, 255, 0.8)',
            fontSize: 11,
            margin: 8
          },
          splitLine: {
            lineStyle: {
              color: 'rgba(255, 255, 255, 0.1)',
              type: 'dashed'
            }
          }
        },
        series: series
      };
      this.lineChart.setOption(option, true);
    },
    handleResize() {
      if (this.resizeTimer) {
        clearTimeout(this.resizeTimer);
      }
      this.resizeTimer = window.setTimeout(() => {
        this.$nextTick(() => {
          this.safeResizeChart(this.lineChart, this.$refs.lineChart);
        });
      }, 80);
    },
    safeResizeChart(chart, el) {
      if (!chart || !el || (chart.isDisposed && chart.isDisposed())) return;
      const rect = el.getBoundingClientRect();
      if (rect.width < 10 || rect.height < 10) return;
      try {
        chart.resize({
          width: Math.floor(rect.width),
          height: Math.floor(rect.height)
        });
      } catch (error) {
        console.warn('[ECharts resize skipped]', error);
      }
    },
    toggleAlert() {
      this.showAlert = !this.showAlert;
    },
    updateCurrentTime() {
      const now = new Date();
      this.currentTime = now.toLocaleString('zh-CN', {
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit'
      });
    }
  }
}
</script>

<style scoped>
.stability-container {
  display: flex;
  height: 100%;
  width: 100%;
  position: relative;
}

.chart-card {
  background: transparent;
  border-radius: 8px;
  flex: 1;
  display: flex;
  flex-direction: column;
  position: relative;
}

.chart-title {
  font-size: 18px;
  font-weight: bold;
  top: -10px;
  color: #00e5ff;
  text-align: center;
  text-shadow: 0 0 10px rgba(0, 229, 255, 0.7),
               0 0 20px rgba(0, 229, 255, 0.5),
               0 0 30px rgba(0, 229, 255, 0.3);
  letter-spacing: 1px;
  position: relative;
}


.chart-container {
  width: 100%;
  height: 100%;
  flex: 1;
}

/* 触发按钮样式 */
.alert-trigger {
  position: absolute;
  bottom: 20px;
  right: 20px;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 16px;
  background: rgba(255, 87, 34, 0.9);
  border: 1px solid rgba(255, 87, 34, 0.5);
  border-radius: 20px;
  cursor: pointer;
  transition: all 0.3s ease;
  box-shadow: 0 4px 12px rgba(255, 87, 34, 0.3);
  z-index: 10;
}

.alert-trigger:hover {
  background: rgba(255, 87, 34, 1);
  transform: translateY(-2px);
  box-shadow: 0 6px 16px rgba(255, 87, 34, 0.4);
}

.trigger-icon {
  font-size: 16px;
  animation: pulse 2s infinite;
}

.trigger-text {
  color: white;
  font-size: 14px;
  font-weight: bold;
}

@keyframes pulse {
  0% { opacity: 1; }
  50% { opacity: 0.6; }
  100% { opacity: 1; }
}

/* 运行负载警报弹出框样式 */
.resource-load-alert-popup {
  position: absolute;
  bottom: 70px;
  right: 20px;
  width: 320px;
  background: rgba(0, 0, 0, 0.9);
  border-radius: 12px;
  border: 1px solid rgba(0, 229, 255, 0.4);
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.6);
  backdrop-filter: blur(10px);
  z-index: 20;
  animation: slideIn 0.3s ease-out;
}

@keyframes slideIn {
  from {
    opacity: 0;
    transform: translateY(20px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.alert-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 20px 12px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.1);
}

.alert-title {
  font-size: 18px;
  font-weight: bold;
  color: #00e5ff;
  text-shadow: 0 0 8px rgba(0, 229, 255, 0.5);
}

.alert-close {
  color: rgba(255, 255, 255, 0.6);
  font-size: 20px;
  cursor: pointer;
  padding: 4px;
  border-radius: 4px;
  transition: all 0.2s ease;
}

.alert-close:hover {
  color: white;
  background: rgba(255, 255, 255, 0.1);
}

.alert-content {
  padding: 16px 20px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.alert-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px;
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.05);
  transition: all 0.3s ease;
}

.alert-item:hover {
  background: rgba(255, 255, 255, 0.1);
  transform: translateX(4px);
}

.alert-icon {
  font-size: 20px;
  width: 32px;
  text-align: center;
}

.alert-info {
  flex: 1;
}

.alert-label {
  color: rgba(255, 255, 255, 0.9);
  font-size: 14px;
  font-weight: 500;
  margin-bottom: 4px;
}

.alert-value {
  color: #fff;
  font-size: 16px;
  font-weight: bold;
}

.alert-status {
  padding: 6px 12px;
  border-radius: 6px;
  font-size: 12px;
  font-weight: bold;
  white-space: nowrap;
}

.alert-status.warning {
  background: rgba(255, 193, 7, 0.2);
  color: #ffc107;
  border: 1px solid rgba(255, 193, 7, 0.5);
}

.alert-status.danger {
  background: rgba(220, 53, 69, 0.2);
  color: #dc3545;
  border: 1px solid rgba(220, 53, 69, 0.5);
}

.alert-footer {
  padding: 12px 20px;
  border-top: 1px solid rgba(255, 255, 255, 0.1);
  text-align: center;
}

.alert-time {
  color: rgba(255, 255, 255, 0.6);
  font-size: 12px;
}
</style>
