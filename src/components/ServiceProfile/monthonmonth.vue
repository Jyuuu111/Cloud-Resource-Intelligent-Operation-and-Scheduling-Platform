<template>
  <!-- 新增服务月环比组件 - 统一科技感样式 + 颜色校准 -->
  <div class="rate-item">
    <!-- 左侧数字+文字区域 -->
    <div class="text-number-wrapper">
      <div class="rate-value" :class="getRateClass(monthOnMonth)">{{ formattedRate }}</div>
      <div class="rate-title">新增服务月环比</div>
    </div>
    <!-- 右侧图标 -->
    <div class="icon-wrapper">
      <i class="fas fa-arrow-trend-up rate-icon" :class="getRateIconClass(monthOnMonth)"></i>
    </div>
    <!-- 底部装饰线 -->
    <div class="tech-decoration"></div>
  </div>
</template>

<script>
export default {
  name: 'MonthOnMonthRate',
  props: {
    available:{type:Boolean,default:true},
    // 月环比值（小数，如0.125表示12.5%，-0.05表示-5%）
    monthOnMonth: {
      type: [Number, String],
      default: 0.125
    },
    // 是否开启数字滚动动画
    enableScroll: {
      type: Boolean,
      default: true
    },
    // 动画时长（毫秒）
    scrollDuration: {
      type: Number,
      default: 1500
    }
  },
  data() {
    return {
      // 滚动动画中间值
      currentRate: 0,
      timer: null
    }
  },
  computed: {
    // 格式化后的月环比（带滚动动画）
    formattedRate() {
      if(!this.available)return '暂无'
      if (!this.enableScroll) {
        return this.formatRate(this.monthOnMonth)
      }
      return this.formatRate(this.currentRate)
    }
  },
  mounted() {
    // 启动滚动动画
    if (this.enableScroll) {
      this.startRateScroll()
    }
  },
  beforeUnmount() {
    // 清除定时器
    if (this.timer) clearInterval(this.timer)
  },
  methods: {
    /**
     * 格式化百分比（保留1位小数，带正负号）
     * @param {Number|String} rate 小数格式的比率
     */
    formatRate(rate) {
      const num = Number(rate) || 0
      // 保留1位小数，添加正负号和%
      return `${num >= 0 ? '+' : ''}${(num * 100).toFixed(1)}%`
    },

    /**
     * 根据比率值获取样式类（区分正负）
     * @param {Number|String} rate 比率值
     */
    getRateClass(rate) {
      const num = Number(rate) || 0
      if (num > 0) return 'rate-up'
      if (num < 0) return 'rate-down'
      return 'rate-flat'
    },

    /**
     * 根据比率值获取图标样式类
     * @param {Number|String} rate 比率值
     */
    getRateIconClass(rate) {
      const num = Number(rate) || 0
      if (num > 0) return 'icon-up'
      if (num < 0) return 'icon-down'
      return 'icon-flat'
    },

    /**
     * 启动比率滚动动画
     */
    startRateScroll() {
      const target = Number(this.monthOnMonth) || 0
      this.currentRate = 0
      // 计算每帧步长（16ms为浏览器刷新率）
      const step = target / (this.scrollDuration / 16)

      this.timer = setInterval(() => {
        this.currentRate += step
        // 达到目标值后停止
        if (
          (target > 0 && this.currentRate >= target) ||
          (target < 0 && this.currentRate <= target) ||
          (target === 0 && this.currentRate === 0)
        ) {
          this.currentRate = target
          clearInterval(this.timer)
          this.timer = null
        }
      }, 16)
    }
  }
}
</script>

<style scoped>
/* 单个指标模块 - 与所有组件完全统一的样式+尺寸 */
.rate-item {
  position: relative;
  display: flex;
  align-items: center;
  gap: 12px; /* 统一文字-图标间距 */
  min-height: 100px; /* 统一模块高度 */
  width: 100%; /* 占满父容器宽度 */
  padding: 0 20px; /* 统一内边距，避免内容贴边 */
}

/* 左侧数字+文字区域 - 统一层级和布局 */
.text-number-wrapper {
  display: flex;
  flex-direction: column;
  justify-content: center;
  flex: 1;
  position: relative;
  z-index: 1; /* 确保内容在背景上层 */
}

/* 比率数值 - 与所有组件完全统一的字体大小 */
.rate-value {
  font-size: 40px; /* 统一大屏数字字号（原36px→40px） */
  font-weight: bold;
  font-family: 'Courier New', Courier, monospace;
  letter-spacing: 1px;
  line-height: 1;
  margin-bottom: 8px; /* 统一数字-标题间距（原6px→8px） */
  text-shadow: 0 0 8px rgba(0, 0, 0, 0.2);
}

/* 数值样式区分：增长/下降/持平（保留原有配色，统一发光效果） */
.rate-up {
  color: #00e08f;
  text-shadow: 0 0 10px rgba(0, 224, 143, 0.6), 0 0 20px rgba(0, 224, 143, 0.3);
}
.rate-down {
  color: #ff6b6b;
  text-shadow: 0 0 10px rgba(255, 107, 107, 0.6), 0 0 20px rgba(255, 107, 107, 0.3);
}
.rate-flat {
  color: #00dbff;
  text-shadow: 0 0 10px rgba(0, 219, 255, 0.6), 0 0 20px rgba(0, 219, 255, 0.3);
}

/* 指标标题 - 与所有组件完全统一的字体大小 */
.rate-title {
  font-size: 14px; /* 统一标题字号 */
  color: rgba(255, 255, 255, 0.7);
  letter-spacing: 0.5px;
  line-height: 1;
}

/* 右侧图标容器 - 与所有组件完全统一的尺寸 */
.icon-wrapper {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 60px; /* 统一图标容器宽度 */
  height: 60px; /* 统一图标容器高度 */
  background: transparent;
  flex-shrink: 0;
  position: relative;
  z-index: 1; /* 确保图标在背景上层 */
}

/* 图标样式 - 与所有组件完全统一的大小（原36px→48px） */
.rate-icon {
  font-size: 48px; /* 统一大屏图标大小 */
  transition: all 0.3s ease;
}

/* 图标颜色区分（保留原有配色，统一发光效果） */
.icon-up {
  color: #00e08f;
  text-shadow: 0 0 12px rgba(0, 224, 143, 0.8), 0 0 25px rgba(0, 224, 143, 0.5);
}
.icon-down {
  color: #ff6b6b;
  text-shadow: 0 0 12px rgba(255, 107, 107, 0.8), 0 0 25px rgba(255, 107, 107, 0.5);
}
.icon-flat {
  color: #00dbff;
  text-shadow: 0 0 12px rgba(0, 219, 255, 0.8), 0 0 25px rgba(0, 219, 255, 0.5);
}

/* 图标hover效果 - 统一缩放比例和发光强度 */
.rate-item:hover .rate-icon {
  transform: scale(1.1); /* 统一hover缩放 */
}
.icon-up:hover {
  text-shadow: 0 0 15px rgba(0, 224, 143, 1), 0 0 30px rgba(0, 224, 143, 0.7);
}
.icon-down:hover {
  text-shadow: 0 0 15px rgba(255, 107, 107, 1), 0 0 30px rgba(255, 107, 107, 0.7);
}
.icon-flat:hover {
  text-shadow: 0 0 15px rgba(0, 219, 255, 1), 0 0 30px rgba(0, 219, 255, 0.7);
}

/* 底部科技感装饰线 - 保持科技蓝（非绿色），统一层级 */
.tech-decoration {
  position: absolute;
  bottom: 0;
  left: 0;
  width: 100%;
  height: 1px;
  animation: shimmer 3s infinite linear;
  background: linear-gradient(90deg, transparent, #00dbff, transparent); /* 确认非绿色，用科技蓝 */
  z-index: 2; /* 装饰线在最上层 */
}

/* 装饰线闪烁动画 - 保持原有逻辑 */
@keyframes shimmer {
  0% {
    background-position: -100% 0;
  }
  100% {
    background-position: 100% 0;
  }
}

/* 响应式适配 - 与所有组件完全统一的尺寸调整 */
@media (max-width: 480px) {
  .rate-value {
    font-size: 32px; /* 统一小屏数字字号（原28px→32px） */
  }
  .rate-title {
    font-size: 12px; /* 统一小屏标题字号 */
  }
  .rate-icon {
    font-size: 38px; /* 统一小屏图标大小（原30px→38px） */
  }
  .icon-wrapper {
    width: 50px; /* 统一小屏图标容器宽度 */
    height: 50px; /* 统一小屏图标容器高度 */
  }
  .rate-item {
    gap: 10px; /* 统一小屏间距 */
    min-height: 80px; /* 统一小屏模块高度 */
    padding: 0 15px; /* 统一小屏内边距 */
  }
}
</style>