<template>
  <div class="chart-card">
    <div class="chart-title">服务类型贡献分布</div>
    <div class="chart-container" ref="chart"></div>
  </div>
</template>

<script>
import { getProfileServiceTypeDistribution } from '@/api/profile'

// 各类型配色（按顺序分配）
const CATEGORY_COLORS = ['#ff6b6b', '#4ecdc4', '#45b7d1', '#96ceb4', '#feca57', '#ff9ff3', '#54a0ff', '#5f27cd']

export default {
  name: 'ServiceTypeDistribution',
  props:{profileData:{type:Array,default:null}},
  emits:['select'],
  watch:{profileData:{deep:true,handler(value){if(value){this.chartData=value;this.renderChart()}}}},
  data() {
    return {
      chart: null,
      resizeTimer: null,
      chartData: [
        {
          value: 10.00,
          name: 'API服务',
          color: '#ff6b6b'
        },
        {
          value: 20.00,
          name: '批处理',
          color: '#4ecdc4'
        },
        {
          value: 39.72,
          name: '内部服务',
          color: '#45b7d1'
        },
        {
          value: 35.33,
          name: '边缘服务',
          color: '#96ceb4'
        },
        {
          value: 27.47,
          name: 'Web服务',
          color: '#feca57'
        },
        {
          value: 28.73,
          name: '开发服务',
          color: '#ff9ff3'
        }
      ]
    }
  },
  mounted() {
    this.initChart();
    if(this.profileData){this.chartData=this.profileData;this.renderChart()}else this.fetchChartData();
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
    /**
     * 从后端获取服务类型分布数据并更新图表
     */
    async fetchChartData() {
      try {
        const res = await getProfileServiceTypeDistribution();
        if (res.code === 0 && Array.isArray(res.data) && res.data.length) {
          const total = res.data.reduce((sum, item) => sum + Number(item.value || 0), 0);
          if (total > 0) {
            // 将服务数转换为占比百分数，与图表 {c}% 展示格式保持一致
            this.chartData = res.data.map((item, index) => ({
              name: item.name,
              value: Number(((Number(item.value) / total) * 100).toFixed(2)),
              color: CATEGORY_COLORS[index % CATEGORY_COLORS.length]
            }));
            this.renderChart();
          }
        }
      } catch (e) {
        console.error('获取服务类型分布数据失败:', e);
      }
    },

    initChart() {
      this.chart = this.$echarts.init(this.$refs.chart);
      this.chart.on('click',p=>{if(p.componentType==='series')this.$emit('select',p.name)});
      this.chart.on('legendselectchanged',p=>{this.chart.dispatchAction({type:'legendAllSelect'});this.$emit('select',p.name)});
      this.renderChart();
    },

    renderChart() {
      if (!this.chart) return;
      // 计算总百分比用于显示实际占比
      const total = this.chartData.reduce((sum, item) => sum + item.value, 0);
      const processedData = this.chartData.map(item => ({
        ...item,
        actualPercentage: (total ? (item.value / total) * 100 : 0).toFixed(2)
      }));

      const option = {
        backgroundColor: 'transparent',
        textStyle: {
          color: '#fff'
        },
        tooltip: {
          trigger: 'item',
          formatter: (params) => {
            const data = params.data;
            return `${data.name}<br/>占比: ${data.actualPercentage}%<br/>数值: ${data.value}`;
          },
          backgroundColor: 'rgba(0, 0, 0, 0.8)',
          borderColor: '#409EFF',
          borderWidth: 1,
          textStyle: {
            color: '#fff'
          }
        },
        legend: {
          type: 'scroll',
          orient: 'vertical',
          right: '0%',
          top: '10%',
          width: '32%',
          height: '75%',
          itemGap: 8,
          textStyle: {
            color: '#fff',
            fontSize: 11,
            rich: {
              name: {
                width: 50,
                fontSize: 11
              },
              percent: {
                width: 35,
                align: 'right',
                fontSize: 11,
                color: '#4ecdc4'
              }
            }
          },
          formatter: (name) => {
            const item = processedData.find(d => d.name === name);
            if (item) {
              return `{name|${name}}{percent|${item.actualPercentage}%}`;
            }
            return name;
          },
          itemWidth: 10,
          itemHeight: 10,
          pageTextStyle: {
            color: '#fff'
          }
        },
        series: [
          {
            name: '服务类型分布',
            type: 'pie',
            radius: ['30%', '60%'], // 缩小饼图半径
            center: ['38%', '50%'],
            avoidLabelOverlap: true,
            itemStyle: {
              borderColor: '#001529',
              borderWidth: 2
            },
            label: {
              show: true,
              position: 'outside',
              formatter: params => `${params.name}\n${params.data.actualPercentage}%`,
              color: '#fff',
              fontSize: 10, // 缩小标签字体
              fontWeight: 'bold',
              textShadow: '0 0 3px rgba(0, 0, 0, 0.8)'
            },
            labelLine: {
              show: true,
              length: 10, // 缩短第一段线
              length2: 15, // 缩短第二段线
              smooth: true,
              lineStyle: {
                width: 1.2, // 稍微减小线宽
                color: 'rgba(255, 255, 255, 0.6)'
              }
            },
            // 为特定扇区设置不同的标签位置
            data: processedData.map((item, index) => {
              const dataItem = {
                value: item.value,
                name: item.name,
                actualPercentage: item.actualPercentage,
                itemStyle: {
                  color: item.color
                }
              };
              
              // 为"Web服务"设置特定的标签位置和更短的标签线
              if (item.name === 'Web服务') {
                dataItem.label = {
                  position: 'outside',
                  formatter: params => `${params.name}\n${params.data.actualPercentage}%`,
                  color: '#fff',
                  fontSize: 10, // 缩小Web服务标签字体
                  fontWeight: 'bold',
                  textShadow: '0 0 3px rgba(0, 0, 0, 0.8)',
                  show: true
                };
                dataItem.labelLine = {
                  show: true,
                  length: 8,  // 进一步缩短第一段线
                  length2: 12, // 进一步缩短第二段线
                  smooth: true,
                  lineStyle: {
                    width: 1.2,
                    color: 'rgba(255, 255, 255, 0.6)'
                  }
                };
                // 设置强调效果
                dataItem.emphasis = {
                  scale: true,
                  scaleSize: 8
                };
              }
              
              return dataItem;
            })
          }
        ]
      };
      
      this.chart.setOption(option);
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
  height: 100%;
  width: 100%;
  display: flex;
  flex-direction: column;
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
  min-height: 0;
}
</style>