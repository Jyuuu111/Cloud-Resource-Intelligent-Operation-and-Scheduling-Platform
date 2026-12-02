<template>
  <div class="chart-card full-width">
    <div class="chart-title">不同类型资源负载变化趋势</div>
    <div class="chart-container" ref="chart"></div>
  </div>
</template>

<script>
import { getProfileLoadTrend } from '@/api/profile'

export default {
  name: 'LoadAnalysis',
  props:{profileData:{type:Object,default:null}},
  watch:{profileData:{deep:true,handler(d){if(d)this.applyProfile(d)}}},
  data() {
    return {
      chart: null,
      resizeTimer: null,
      // 默认数据（接口返回后覆盖）
      months: ['1月', '2月', '3月', '4月', '5月', '6月', '7月', '8月', '9月', '10月', '11月', '12月'],
      sensitiveData: [820, 932, 901, 934, 1290, 1330, 1320, 1230, 1220, 1234, 1290, 1330],
      adjustableData: [620, 732, 701, 734, 1090, 1130, 1120, 1030, 1020, 1034, 1090, 1130]
    }
  },
  mounted() {
    this.initChart();
    if(this.profileData)this.applyProfile(this.profileData);else this.fetchLoadTrend();
    window.addEventListener('resize', this.handleResize);
  },
  beforeUnmount() {
    if (this.chart) {
      this.chart.dispose();
    }
    window.removeEventListener('resize', this.handleResize);
    if (this.resizeTimer) {
      clearTimeout(this.resizeTimer);
      this.resizeTimer = null;
    }
  },
  methods: {
    applyProfile(d){this.months=d.months;this.sensitiveData=d.sensitive||d.single?.data||[];this.adjustableData=d.adjustable||[];this.initChart()},
    /**
     * 从后端获取资源负载趋势数据并更新图表
     */
    async fetchLoadTrend() {
      try {
        const res = await getProfileLoadTrend();
        if (res.code === 0 && res.data && res.data.months) {
          this.months = res.data.months;
          this.sensitiveData = res.data.sensitive;
          this.adjustableData = res.data.adjustable;
          if (this.chart) {
            this.chart.setOption({
              xAxis: { data: this.months },
              series: [
                { name: '关键服务', data: this.sensitiveData },
                { name: '弹性任务', data: this.adjustableData }
              ]
            });
          }
        }
      } catch (e) {
        console.error('获取资源负载趋势数据失败:', e);
      }
    },

    initChart() {
      if(!this.chart)this.chart = this.$echarts.init(this.$refs.chart);
      const option = {
        tooltip: {
          trigger: 'axis',
          backgroundColor: 'rgba(0, 0, 0, 0.8)',
          borderColor: '#409EFF',
          borderWidth: 1,
          textStyle: {
            color: '#fff'
          },
          axisPointer: {
            type: 'cross',
            label: {
              backgroundColor: '#6a7985'
            }
          }
        },
        legend: {
          data: ['关键服务', '弹性任务'],
          top: 0,
          right: 10,
          textStyle: {
            color: '#fff',
            fontSize: 11
          },
          itemWidth: 10,
          itemHeight: 6,
          itemGap: 8,
          orient: 'horizontal'
        },
        grid: {
          left: '8%',
          right: '3%', // 修正为正值，确保有足够空间显示12月
          bottom: '12%',
          top: '15%', // 增加上边距，为图例腾出空间
          containLabel: true
        },
        xAxis: {
          type: 'category',
          boundaryGap: true,
          data: this.months,
          axisLine: {
            lineStyle: {
              color: 'rgba(255, 255, 255, 0.6)'
            }
          },
          axisLabel: {
            color: 'rgba(255, 255, 255, 0.8)',
            fontSize: 10, // 稍微减小字体，确保12月能显示
            margin: 6,
            interval: 'auto',
            hideOverlap: true,
            formatter: value => /^\d{4}-\d{2}$/.test(String(value)) ? String(value).slice(5)+'月' : value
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
          name: 'vCPU·h',
          nameLocation: 'end',
          nameTextStyle: {
            color: 'rgba(255, 255, 255, 0.7)',
            fontSize: 9,
            align: 'right',
            verticalAlign: 'top',
            padding: [2, 0, 0, 0]
          },
          axisLine: {
            show: true,
            lineStyle: {
              color: 'rgba(255, 255, 255, 0.6)'
            }
          },
          axisLabel: {
            color: 'rgba(255, 255, 255, 0.8)',
            fontSize: 8,
            margin: 6
          },
          splitLine: {
            lineStyle: {
              color: 'rgba(255, 255, 255, 0.1)',
              type: 'dashed'
            }
          }
        },
        series: [
          {
            name: '关键服务',
            type: 'line',
            smooth: true,
            symbol: 'circle',
            symbolSize: 5,
            lineStyle: {
              width: 2,
              color: '#ff6b6b'
            },
            itemStyle: {
              color: '#ff6b6b',
              borderWidth: 1,
              borderColor: '#fff'
            },
            areaStyle: {
              color: {
                type: 'linear',
                x: 0, y: 0, x2: 0, y2: 1,
                colorStops: [
                  { offset: 0, color: 'rgba(255, 107, 107, 0.3)' },
                  { offset: 1, color: 'rgba(255, 107, 107, 0.05)' }
                ]
              }
            },
            data: this.sensitiveData
          },
          {
            name: '弹性任务',
            type: 'line',
            smooth: true,
            symbol: 'circle',
            symbolSize: 5,
            lineStyle: {
              width: 2,
              color: '#4ecdc4'
            },
            itemStyle: {
              color: '#4ecdc4',
              borderWidth: 1,
              borderColor: '#fff'
            },
            areaStyle: {
              color: {
                type: 'linear',
                x: 0, y: 0, x2: 0, y2: 1,
                colorStops: [
                  { offset: 0, color: 'rgba(78, 205, 196, 0.3)' },
                  { offset: 1, color: 'rgba(78, 205, 196, 0.05)' }
                ]
              }
            },
            data: this.adjustableData
          }
        ]
      };
      if(this.profileData?.single){option.legend.data=[this.profileData.single.name];option.series=[{...option.series[0],name:this.profileData.single.name,data:this.profileData.single.data}];option.yAxis.name='vCPU'}else if(this.profileData){const source=option.series[1];option.legend.data.push('常规服务');option.series.push({...source,name:'常规服务',data:this.profileData.general||[],lineStyle:{...source.lineStyle,color:'#45b7d1'},itemStyle:{...source.itemStyle,color:'#45b7d1'},areaStyle:{color:'rgba(69,183,209,.12)'}})}
      this.chart.setOption(option,{replaceMerge:['series']});
    },
    handleResize() {
      if (this.resizeTimer) {
        clearTimeout(this.resizeTimer);
      }
      this.resizeTimer = window.setTimeout(() => {
        this.$nextTick(() => {
          this.safeResizeChart(this.chart, this.$refs.chart);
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
    }
  }
}
</script>

<style scoped>
.chart-card {
  background: transparent;
  border-radius: 8px;
  height: 100%; /* 恢复为100% */
  width: 100%; /* 添加宽度100% */
  display: flex;
  flex-direction: column;
  position: relative;
}

.chart-title {
  font-size: 18px; /* 统一为18px */
  font-weight: bold;
  top: -10px;
  margin-bottom: 15px;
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
</style>
