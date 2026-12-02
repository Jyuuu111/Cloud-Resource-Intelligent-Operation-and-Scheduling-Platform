/**
 * ECharts 主题与选项批处理
 * ------------------------------------------------------------------
 * 职责：把「图表长什么样」收敛到一处，业务组件只负责喂数据。
 * 注意：此处出现的色值必须与 styles/tokens.css 保持一致。
 */

export const palette = {
  blue: '#4285f4',
  blueSoft: '#6ba6ff',
  cyan: '#00f7ff',
  cyanDeep: '#00bfff',
  ok: '#2ee6a8',
  warn: '#fbbf24',
  danger: '#ff6b81',
  info: '#38bdf8',
  text1: '#eaf4ff',
  text2: '#a9bedb',
  text3: '#6d86ad',
  gridLine: 'rgba(36, 54, 94, 0.55)',
  axisLine: 'rgba(0, 191, 255, 0.28)'
}

export const seriesColors = [
  palette.cyanDeep,
  palette.blue,
  palette.cyan,
  palette.info,
  palette.warn,
  palette.ok
]

const axisBase = {
  axisLine: { lineStyle: { color: palette.axisLine } },
  axisTick: { show: false },
  axisLabel: { color: palette.text3, fontSize: 11 },
  splitLine: { lineStyle: { color: palette.gridLine, type: 'dashed' } }
}

export function categoryAxis(extra = {}) {
  return { type: 'category', ...axisBase, ...extra }
}

export function valueAxis(extra = {}) {
  return { type: 'value', ...axisBase, ...extra }
}

/** 统一的 tooltip 样式（深色玻璃质感） */
export const tooltipStyle = {
  backgroundColor: 'rgba(11, 20, 40, 0.94)',
  borderColor: 'rgba(0, 191, 255, 0.45)',
  borderWidth: 1,
  padding: [8, 12],
  textStyle: { color: palette.text1, fontSize: 12 },
  extraCssText: 'box-shadow: 0 8px 24px rgba(0, 0, 0, 0.45); border-radius: 8px;'
}

/** 折线渐变面积色 */
export function areaGradient(color, from = 0.28, to = 0.02) {
  return {
    type: 'linear',
    x: 0,
    y: 0,
    x2: 0,
    y2: 1,
    colorStops: [
      { offset: 0, color: withAlpha(color, from) },
      { offset: 1, color: withAlpha(color, to) }
    ]
  }
}

/** #rrggbb -> rgba() */
export function withAlpha(hex, alpha) {
  const value = hex.replace('#', '')
  const bigint = parseInt(value.length === 3 ? value.split('').map((c) => c + c).join('') : value, 16)
  const r = (bigint >> 16) & 255
  const g = (bigint >> 8) & 255
  const b = bigint & 255
  return `rgba(${r}, ${g}, ${b}, ${alpha})`
}

/**
 * 生成基础 option：统一背景透明、字体、tooltip、网格留白。
 * 业务侧用 buildOption({...}) 后直接交给 BaseChart。
 */
export function buildOption(partial = {}) {
  const { grid, legend, ...rest } = partial
  return {
    backgroundColor: 'transparent',
    textStyle: { color: palette.text2, fontFamily: 'Microsoft YaHei, sans-serif' },
    animationDuration: 700,
    animationEasing: 'cubicOut',
    grid: { left: 8, right: 14, top: 34, bottom: 4, containLabel: true, ...(grid || {}) },
    legend: {
      top: 0,
      right: 4,
      itemWidth: 8,
      itemHeight: 8,
      icon: 'circle',
      textStyle: { color: palette.text2, fontSize: 11 },
      ...(legend || {})
    },
    ...rest,
    tooltip: { trigger: 'axis', ...tooltipStyle, ...(rest.tooltip || {}) }
  }
}

/** 风险等级 -> 颜色 */
export const riskColor = {
  低: palette.ok,
  中: palette.warn,
  高: palette.danger
}

/** 节点归属 -> 颜色 */
export const nodeColor = {
  A: palette.cyanDeep,
  B: palette.blue,
  C: palette.warn
}
