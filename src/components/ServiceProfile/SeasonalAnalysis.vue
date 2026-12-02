<template>
  <div class="chart-card">
        <div class="chart-title">季节典型日资源负载对比</div>
        <div class="chart-subtitle">
          当前：<span class="hl">{{ currentSeasonLabel }}</span>典型日曲线（24h）
          ｜对照：
          <select class="compare-select" v-model="compareSeason" @change="onCompareChange">
            <option
              v-for="s in compareCandidates"
              :key="s"
              :value="s"
            >
              {{ getSeasonLabel(s) }}
            </option>
          </select>
          ｜差值柱：当前 - 对照
        </div>

    <div class="chart-container" ref="chart"></div>
  </div>
</template>

<script>
import { getSeasonalCompare } from '@/api/profile'

export default {
  name: 'SeasonalTypicalDay',
  watch:{profileData:{deep:true,handler(){if(this.chart)this.refreshData()}}},
  props: {
    profileData:{type:Object,default:null},
    serviceId: { type: [String, Number], default: '' },
    stat: { type: String, default: 'p50' },     // p50 / mean ...
    dayType: { type: String, default: 'workday' } // workday / all ...
  },
  data() {
    return {
      chart: null,
      resizeTimer: null,
      currentSeason: '',
      compareSeason: '',
      currentSeasonLabel: '',
      utilizationSeries: [],
      compareSeries: [],
      diffSeries: [],
      hours: Array.from({ length: 24 }, (_, i) => String(i).padStart(2, '0')),
      loading: false
    }
  },
  computed: {
    compareCandidates() {
      const all = ['spring', 'summer', 'autumn', 'winter']
      return all.filter(s => s !== this.currentSeason)
    },
    compareSeasonLabel() {
      return this.getSeasonLabel(this.compareSeason)
    }
  },
  mounted() {
    this.initSeasons()
    this.initChart()
    this.refreshData()
    window.addEventListener('resize', this.handleResize)
  },
  beforeUnmount() {
    window.removeEventListener('resize', this.handleResize)
    if (this.chart) this.chart.dispose()
    if (this.resizeTimer) {
      clearTimeout(this.resizeTimer)
      this.resizeTimer = null
    }
  },
  methods: {
    initSeasons() {
      const m = new Date().getMonth() + 1
      const season = this.getSeasonByMonth(m)
      const prev = this.getPrevSeason(season)

      this.currentSeason = season
      this.compareSeason = prev
      this.currentSeasonLabel = this.getSeasonLabel(season)
    },

    onCompareChange() {
      // v-model 已更新 compareSeason
      this.refreshData()
    },

    getSeasonByMonth(month) {
      if (month >= 3 && month <= 5) return 'spring'
      if (month >= 6 && month <= 8) return 'summer'
      if (month >= 9 && month <= 11) return 'autumn'
      return 'winter'
    },
    getPrevSeason(season) {
      const order = ['spring', 'summer', 'autumn', 'winter']
      const idx = order.indexOf(season)
      const prevIdx = (idx - 1 + order.length) % order.length
      return order[prevIdx]
    },
    getSeasonLabel(season) {
      const map = { spring: '春季', summer: '夏季', autumn: '秋季', winter: '冬季' }
      return map[season] || '未知季节'
    },

    initChart() {
      this.chart = this.$echarts.init(this.$refs.chart)
      this.chart.setOption(this.buildOption(), true)
    },

    getDiffAxisRange() {
      const arr = Array.isArray(this.diffSeries) ? this.diffSeries : []
      if (!arr.length) return { min: -10, max: 10 }
      const maxAbs = Math.max(...arr.map(v => Math.abs(Number(v) || 0)))
      const pad = maxAbs * 0.2
      const bound = Math.max(5, Math.ceil((maxAbs + pad) * 10) / 10)
      return { min: -bound, max: bound }
    },

    buildOption() {
      const self = this
      const diffRange = this.getDiffAxisRange()

      return {
        backgroundColor: 'transparent',
        grid: { left: '7%', right: '7%', top: 70, bottom: 45, containLabel: true },
        legend: {
          top: 12,
          right: 10,
          data: [`${this.currentSeasonLabel}典型日`, `差值(当前-对照)`],
          textStyle: { color: 'rgba(255,255,255,0.85)', fontSize: 12 },
          itemWidth: 14,
          itemHeight: 8,
          itemGap: 14
        },
        tooltip: {
          trigger: 'axis',
          axisPointer: { type: 'cross', label: { backgroundColor: 'rgba(0,0,0,0.75)' } },
          backgroundColor: 'rgba(0, 0, 0, 0.82)',
          borderColor: 'rgba(0, 229, 255, 0.55)',
          borderWidth: 1,
          textStyle: { color: '#fff' },
          formatter(params) {
            const byName = {}
            params.forEach(p => { byName[p.seriesName] = p })

            const hour = params?.[0]?.axisValue ?? '--'
            const poolName = `${self.currentSeasonLabel}典型日`
            const barName = `差值(当前-对照)`

            const cur = byName[poolName]?.data
            const diff = byName[barName]?.data
            const cmp = (typeof cur === 'number' && typeof diff === 'number') ? (cur - diff) : null
            const fmt = (v) => (typeof v === 'number' ? v.toFixed(1) : '--')

            return `
              <div style="font-size:12px;line-height:1.7">
                <div style="opacity:.9;margin-bottom:4px">
                  <span style="color:rgba(0,229,255,.9)">时刻</span>：${hour}:00
                </div>
                <div>
                  <span style="display:inline-block;width:10px;height:10px;border-radius:2px;background:rgba(0,229,255,.9);margin-right:6px"></span>
                  ${poolName}：<b>${fmt(cur)}</b> vCPU
                </div>
                <div>
                  <span style="display:inline-block;width:10px;height:10px;border-radius:2px;background:rgba(255,255,255,.25);margin-right:6px"></span>
                  ${self.compareSeasonLabel}典型日：<b>${fmt(cmp)}</b> vCPU
                </div>
                <div style="margin-top:2px">
                  <span style="display:inline-block;width:10px;height:10px;border-radius:2px;background:rgba(0,234,255,.35);margin-right:6px"></span>
                  差值(当前-对照)：<b>${fmt(diff)}</b> vCPU
                </div>
              </div>
            `
          }
        },
        xAxis: {
          type: 'category',
          data: this.hours,
          axisLine: { lineStyle: { color: 'rgba(255,255,255,0.55)' } },
          axisTick: { lineStyle: { color: 'rgba(255,255,255,0.25)' } },
          axisLabel: { color: 'rgba(255,255,255,0.8)', fontSize: 11, margin: 10 }
        },
        yAxis: [
          {
            type: 'value',
            name: '资源负载(vCPU)',
            nameTextStyle: { color: 'rgba(255,255,255,0.65)' },
            axisLine: { show: true, lineStyle: { color: 'rgba(255,255,255,0.55)' } },
            axisLabel: { color: 'rgba(255,255,255,0.8)', fontSize: 11 },
            splitLine: { lineStyle: { color: 'rgba(255,255,255,0.10)', type: 'dashed' } }
          },
          {
            type: 'value',
            name: '差值(vCPU)',
            min: diffRange.min,
            max: diffRange.max,
            nameTextStyle: { color: 'rgba(255,255,255,0.60)' },
            axisLine: { show: true, lineStyle: { color: 'rgba(255,255,255,0.45)' } },
            axisLabel: { color: 'rgba(255,255,255,0.75)', fontSize: 11 },
            splitLine: { show: false }
          }
        ],
        series: [
          {
            name: `差值(当前-对照)`,
            type: 'bar',
            yAxisIndex: 1,
            barWidth: 10,
            z: 1,
            itemStyle: {
              borderRadius: [4, 4, 4, 4],
              color: function (p) {
                return p.value >= 0
                  ? 'rgba(0, 229, 255, 0.30)'
                  : 'rgba(255, 255, 255, 0.14)'
              }
            },
            data: this.diffSeries
          },
          {
            name: `${this.currentSeasonLabel}典型日`,
            type: 'line',
            yAxisIndex: 0,
            smooth: true,
            z: 3,
            symbol: 'circle',
            symbolSize: 6,
            lineStyle: { width: 3, color: '#00e5ff' },
            itemStyle: { color: '#00e5ff', borderWidth: 2, borderColor: '#fff' },
            areaStyle: {
              color: {
                type: 'linear',
                x: 0, y: 0, x2: 0, y2: 1,
                colorStops: [
                  { offset: 0, color: 'rgba(0, 229, 255, 0.20)' },
                  { offset: 1, color: 'rgba(0, 229, 255, 0.04)' }
                ]
              }
            },
            data: this.utilizationSeries
          },
          {
            name: 'zero-line',
            type: 'line',
            yAxisIndex: 1,
            symbol: 'none',
            lineStyle: { width: 1, color: 'rgba(255,255,255,0.22)' },
            tooltip: { show: false },
            data: this.hours.map(() => 0),
            z: 2
          }
        ]
      }
    },

    async refreshData() {
      if(this.profileData){this.applySeries(this.profileData.seasons[this.currentSeason]||Array(24).fill(0),this.profileData.seasons[this.compareSeason]||Array(24).fill(0));return}
      if (this.loading) return
      this.loading = true
      try {
        const res = await this.fetchTypicalDayFromApi()
        const cur = res?.current
        const cmp = res?.compare
        if (this.isValid24(cur) && this.isValid24(cmp)) {
          this.applySeries(cur, cmp)
        } else {
          const mock = this.buildMock()
          this.applySeries(mock.current, mock.compare)
        }
      } catch (e) {
        const mock = this.buildMock()
        this.applySeries(mock.current, mock.compare)
      } finally {
        this.loading = false
      }
    },

    async fetchTypicalDayFromApi() {
      const params = {
        serviceId: this.serviceId || '',
        stat: this.stat,
        dayType: this.dayType,
        currentSeason: this.currentSeason,
        compareSeason: this.compareSeason
      }
      const resp = await getSeasonalCompare(params)
      const okResp = resp?.code === 0 && resp?.data
      if (!okResp) return null
      return { current: resp.data.current, compare: resp.data.compare }
    },

    applySeries(current, compare) {
      this.utilizationSeries = current.map(v => Number(v))
      const cmp = compare.map(v => Number(v))
      this.diffSeries = this.utilizationSeries.map((v, i) => Number((v - cmp[i]).toFixed(2)))
      if (!this.chart) this.initChart()
      this.chart.setOption(this.buildOption(), true)
    },

    isValid24(arr) {
      if (!Array.isArray(arr) || arr.length !== 24) return false
      return arr.every(v => typeof v === 'number' || (typeof v === 'string' && v !== ''))
    },

    buildMock() {
      const base = this.hours.map((_, h) => {
        const night = 30 + 5 * Math.cos((h / 24) * Math.PI * 2)
        const morning = 12 * Math.exp(-Math.pow((h - 9) / 2.8, 2))
        const afternoon = 18 * Math.exp(-Math.pow((h - 15) / 3.2, 2))
        const evening = 25 * Math.exp(-Math.pow((h - 20) / 2.5, 2))
        return night + morning + afternoon + evening
      })
      const seasonBoost = (season, h) => {
        if (season === 'summer') return 1 + 0.18 * Math.exp(-Math.pow((h - 15) / 3.0, 2))
        if (season === 'winter') return 1 + 0.20 * Math.exp(-Math.pow((h - 20) / 2.8, 2))
        if (season === 'autumn') return 1 + 0.08 * Math.exp(-Math.pow((h - 19) / 3.2, 2))
        if (season === 'spring') return 1 + 0.06 * Math.exp(-Math.pow((h - 14) / 3.6, 2))
        return 1
      }
      const current = base.map((v, h) => Number((v * seasonBoost(this.currentSeason, h)).toFixed(1)))
      const compare = base.map((v, h) => Number((v * seasonBoost(this.compareSeason, h)).toFixed(1)))
      return { current, compare }
    },

    handleResize() {
      if (this.resizeTimer) {
        clearTimeout(this.resizeTimer)
      }
      this.resizeTimer = window.setTimeout(() => {
        this.$nextTick(() => {
          this.safeResizeChart(this.chart, this.$refs.chart)
        })
      }, 80)
    },
    safeResizeChart(chart, el) {
      if (!chart || !el || (chart.isDisposed && chart.isDisposed())) return
      const rect = el.getBoundingClientRect()
      if (rect.width < 10 || rect.height < 10) return
      try {
        chart.resize({
          width: Math.floor(rect.width),
          height: Math.floor(rect.height)
        })
      } catch (error) {
        console.warn('[ECharts resize skipped]', error)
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

.chart-subtitle {
  font-size: 12px;
  color: rgba(255,255,255,0.78);
  letter-spacing: 0.4px;
}

.hl { color: rgba(0, 229, 255, 0.95); font-weight: 800; }

/* ✅ 下拉列表：科技感 select */
.compare-select{
  height: 26px;
  padding: 0 10px;
  margin: 0 4px;
  border-radius: 10px;
  border: 1px solid rgba(0, 229, 255, 0.22);
  background: rgba(0, 229, 255, 0.08);
  color: rgba(255,255,255,0.92);
  outline: none;
  cursor: pointer;
  font-size: 12px;
  font-weight: 800;
  letter-spacing: 0.5px;
  box-shadow: 0 0 14px rgba(0, 229, 255, 0.06);
}
.compare-select:focus{
  border-color: rgba(0, 229, 255, 0.35);
  box-shadow: 0 0 18px rgba(0, 229, 255, 0.10);
}
.compare-select option{
  background: rgba(10, 20, 40, 0.98);
  color: #fff;
}

.chart-container {
  width: 100%;
  height: 100%;
  flex: 1;
}
</style>
