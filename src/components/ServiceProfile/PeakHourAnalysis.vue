<template>
  <div class="stability-container">
    <div class="chart-card">
      <!-- 修改标题：尖峰时段分布（24小时） -->
      <div class="chart-title">尖峰时段分布（24小时）</div>
      <div class="chart-container" ref="lineChart"></div>
    </div>
  </div>
</template>

<script>
// 补充ECharts导入（如果全局未挂载$echarts，需保留这行）
import * as echarts from 'echarts'
import { getProfilePeakHour } from '@/api/profile'

export default {
  name: 'PeakHourDistribution',
  props:{profileData:{type:Object,default:null}},
  emits:['point'],
  watch:{profileData:{deep:true,handler(d){if(d)this.applyProfile(d)}}},
  data() {
    return {
      lineChart: null,
      resizeTimer: null,
      // 默认尖峰资源负载数据（接口返回后覆盖）
      peakHours: Array.from({ length: 24 }, (_, i) => `${i}点`),
      peakData: [0, 0, 0, 0, 0, 10, 25, 40, 60, 50, 45, 55,
                 70, 85, 90, 75, 60, 50, 40, 30, 20, 10, 5, 0]
      // 移除无用变量：showAlert、currentTime
    }
  },
  mounted() {
    this.initLineChart();
    if(this.profileData)this.applyProfile(this.profileData);else this.fetchPeakHourData();
    window.addEventListener('resize', this.handleResize);
    // 移除无用方法调用：this.updateCurrentTime()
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
    applyProfile(d){this.peakHours=d.hours;this.peakData=d.data;if(this.lineChart)this.lineChart.setOption(this.buildOption(),true)},
    /**
     * 从后端获取24小时尖峰资源负载数据并更新图表
     */
    async fetchPeakHourData() {
      try {
        const res = await getProfilePeakHour();
        if (res.code === 0 && res.data && Array.isArray(res.data.data)) {
          this.peakHours = res.data.hours;
          this.peakData = res.data.data.map(v => Number(v));
          if (this.lineChart) {
            
      this.lineChart.setOption(this.buildOption(), true);
          }
        }
      } catch (e) {
        console.error('获取尖峰时段数据失败:', e);
      }
    },

    initLineChart() {
      // 兼容全局挂载和局部导入两种方式
      this.lineChart = (this.$echarts || echarts).init(this.$refs.lineChart);
      this.lineChart.on('click',p=>{if(p.componentType==='series')this.$emit('point',{hour:this.peakHours[p.dataIndex],load:this.peakData[p.dataIndex],unit:this.profileData?.unit||'MW'})});
      this.lineChart.setOption(this.buildOption(), true);
    },

    /**
     * 尖峰时段图表配置（数据来自 this.peakData）
     */
    buildOption() {
      // 找到尖峰时刻索引及Y轴量程
      const peakIdx = this.peakData.indexOf(Math.max(...this.peakData));
      const yMax = Math.max(20, Math.ceil((Math.max(...this.peakData) + 10) / 20) * 20);

      const option = {
        // 无背景色
        backgroundColor: 'transparent',
        // 提示框（保留科技感样式，适配尖峰数据）
        tooltip: {
          trigger: 'axis',
          backgroundColor: 'rgba(0, 0, 0, 0.8)',
          borderColor: '#00e5ff', // 匹配标题科技蓝
          borderWidth: 1,
          textStyle: {
            color: '#fff'
          },
          formatter: (params) => {
            return `
              <div style="font-weight: bold; margin-bottom: 5px;">${params[0].axisValue}</div>
              <div style="display: flex; align-items: center; margin: 2px 0;">
                <span style="display: inline-block; width: 10px; height: 10px; background: ${params[0].color}; margin-right: 5px; border-radius: 2px;"></span>
                <span style="flex: 1;">尖峰资源负载:</span>
                <span style="font-weight: bold; margin-left: 10px;">${params[0].value} ${this.profileData?.unit||'MW'}</span>
              </div>
            `;
          },
          // 科技感轴线提示
          axisPointer: {
            type: 'line',
            lineStyle: {
              color: 'rgba(0, 229, 255, 0.8)',
              width: 1,
              type: 'dashed'
            }
          }
        },
        // 移除无用的图例（单系列无需图例）
        grid: {
          left: '5%',
          right: '5%',
          bottom: '12%',
          top: '15%',
          containLabel: true
        },
        // X轴：24小时刻度
        xAxis: {
          type: 'category',
          boundaryGap: true,
          data: this.peakHours,
          axisLine: {
            lineStyle: {
              color: 'rgba(0, 229, 255, 0.6)' // 科技蓝轴线
            }
          },
          axisLabel: {
            color: 'rgba(255, 255, 255, 0.8)',
            fontSize: 11,
            margin: 10,
            interval: 'auto',
            hideOverlap: true
          },
          axisTick: {
            show: true,
            alignWithLabel: true,
            lineStyle: {
              color: 'rgba(0, 229, 255, 0.3)'
            }
          }
        },
        // Y轴：尖峰资源负载(MW)
        yAxis: {
          type: 'value',
          name: `尖峰资源负载 (${this.profileData?.unit||'MW'})`,
          nameTextStyle: {
            color: 'rgba(0, 229, 255, 0.7)',
            fontSize: 12
          },
          min: 0,
          max: yMax,
          interval: yMax / 5,
          axisLine: {
            show: true,
            lineStyle: {
              color: 'rgba(0, 229, 255, 0.6)'
            }
          },
          axisLabel: {
            color: 'rgba(255, 255, 255, 0.8)',
            fontSize: 11,
            margin: 8
          },
          splitLine: {
            lineStyle: {
              color: 'rgba(0, 229, 255, 0.1)', // 科技蓝虚线网格
              type: 'dashed'
            }
          }
        },
        // 系列：24小时尖峰资源负载柱状图（科技感渐变）
        series: [
          {
            name: '尖峰资源负载',
            type: 'bar',
            barWidth: '60%',
            // 科技蓝渐变柱状图
            itemStyle: {
              borderRadius: [4, 4, 0, 0],
              color: new echarts.graphic.LinearGradient(
                0, 0, 0, 1,
                [
                  { offset: 0, color: 'rgba(0, 229, 255, 0.8)' },
                  { offset: 1, color: 'rgba(0, 150, 167, 0.5)' }
                ]
              )
            },
            // hover发光动效
            emphasis: {
              itemStyle: {
                color: new echarts.graphic.LinearGradient(
                  0, 0, 0, 1,
                  [
                    { offset: 0, color: 'rgba(0, 229, 255, 1)' },
                    { offset: 1, color: 'rgba(0, 150, 167, 0.8)' }
                  ]
                ),
                shadowBlur: 8,
                shadowColor: 'rgba(0, 229, 255, 0.5)'
              },
              scale: true,
              scaleSize: 1
            },
            // 标注尖峰时段（14点）
            markPoint: {
              symbol: 'pin',
              symbolSize: 40,
              itemStyle: {
                color: 'rgba(255, 87, 34, 0.9)',
                shadowBlur: 10,
                shadowColor: 'rgba(255, 87, 34, 0.6)'
              },
              label: {
                color: '#fff',
                fontSize: 10,
                fontWeight: 'bold'
              },
              data: [
                {
                  name: '尖峰时段',
                  value: `${peakIdx}点`,
                  xAxis: this.peakHours[peakIdx],
                  yAxis: this.peakData[peakIdx] + 5
                }
              ]
            },
            data: this.peakData
          }
        ]
      };
      return option;
    },
    // 保留自适应方法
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
    // 移除无用方法：toggleAlert、updateCurrentTime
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

/* 标题样式：保留科技感，适配新标题 */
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

/* 移除所有无用的alert相关样式 */
</style>
