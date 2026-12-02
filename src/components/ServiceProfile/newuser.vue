<template>
  <!-- 本月新增服务数量展示 - 无背景色 + 新布局 -->
  <div class="user-count-container">
    <!-- 左侧文字数字区域 -->
    <div class="text-number-wrapper">
      <!-- 左上：大字号数字 -->
      <div class="count" ref="countRef">{{ formattedCount }}</div>
      <!-- 左下：小字号标题 -->
      <div class="title">本月新增服务数量</div>
    </div>
    
    <!-- 右侧图标区域 - 更换为新增服务图标 -->
    <div class="icon-wrapper">
      <i class="fas fa-user-plus user-icon"></i>
    </div>
    
    <!-- 科技感装饰线条（保留科技感） -->
    <div class="tech-decoration"></div>
  </div>
</template>

<script>
export default {
  name: 'UserCountCard',
  props: {
    available:{type:Boolean,default:true},
    // 接收外部传入的服务数量（默认值示例）
    count: {
      type: [Number, String],
      default: 125
    },
    // 是否开启数字滚动动画
    enableScroll: {
      type: Boolean,
      default: true
    },
    // 滚动动画时长（毫秒）
    scrollDuration: {
      type: Number,
      default: 1500
    }
  },
  data() {
    return {
      currentCount: 0, // 滚动动画的中间值
      timer: null // 定时器
    }
  },
  computed: {
    // 格式化数字（添加千分位）
    formattedCount() {
      if(!this.available)return '暂无'
      if (!this.enableScroll) {
        return this.formatNumber(this.count)
      }
      return this.formatNumber(Math.floor(this.currentCount))
    }
  },
  mounted() {
    // 组件挂载后执行数字滚动动画
    if (this.enableScroll) {
      this.startCountScroll()
    }
  },
  beforeUnmount() {
    // 清除定时器，防止内存泄漏
    if (this.timer) {
      clearInterval(this.timer)
      this.timer = null
    }
  },
  methods: {
    // 数字千分位格式化
    formatNumber(num) {
      if (typeof num !== 'number') {
        num = Number(num) || 0
      }
      return num.toLocaleString('zh-CN')
    },

    // 数字滚动动画逻辑
    startCountScroll() {
      const target = Number(this.count) || 0
      if (target === 0) {
        this.currentCount = 0
        return
      }

      // 计算每帧需要增加的数值
      const step = target / (this.scrollDuration / 16)
      this.currentCount = 0

      this.timer = setInterval(() => {
        this.currentCount += step
        // 达到目标值后停止定时器
        if (this.currentCount >= target) {
          this.currentCount = target
          clearInterval(this.timer)
          this.timer = null
        }
      }, 16) // 约60帧/秒
    }
  }
}
</script>

<style scoped>
/* 核心容器 - 无背景色 + 占满空间 + 缩小间距 */
.user-count-container {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px; /* 缩小图标与文字间距 */
  padding: 10px 0;
  border: none;
  background: transparent;
  width: 100%; /* 占满父容器宽度 */
  /* 移除最大宽度限制，确保占满空间 */
  min-height: 100px; /* 增高模块，适配更大图标 */
}

/* 左侧文字数字区域（左上数字、左下标题） */
.text-number-wrapper {
  display: flex;
  flex-direction: column;
  justify-content: center;
  flex: 1; /* 占满除图标外的所有空间 */
}

/* 左上数字 - 大字号 + 科技感（适配布局） */
.count {
  font-size: 40px; /* 适当增大字号 */
  font-weight: bold;
  color: #00dbff;
  font-family: 'Courier New', Courier, monospace;
  letter-spacing: 1px;
  text-shadow: 
    0 0 10px rgba(0, 219, 255, 0.6),
    0 0 20px rgba(0, 219, 255, 0.3);
  line-height: 1;
  margin-bottom: 8px; /* 微调数字和标题间距 */
}

/* 左下标题 - 小字号（适配布局） */
.title {
  font-size: 14px; /* 适当增大标题 */
  color: rgba(255, 255, 255, 0.7);
  letter-spacing: 0.5px;
  line-height: 1;
}

/* 右侧图标容器 - 增大尺寸 */
.icon-wrapper {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 60px; /* 从50px增至60px */
  height: 60px; /* 从50px增至60px */
  background: transparent;
  flex-shrink: 0;
}

/* 新增服务图标样式 - 显著增大尺寸 + 增强科技感发光 */
.user-icon {
  font-size: 48px; /* 从42px增至48px */
  color: #00dbff;
  text-shadow: 
    0 0 12px rgba(0, 219, 255, 0.8),
    0 0 25px rgba(0, 219, 255, 0.5),
    0 0 40px rgba(0, 219, 255, 0.2);
  transition: all 0.3s ease;
}

.user-count-container:hover .user-icon {
  transform: scale(1.1); /* 增大hover缩放比例 */
  text-shadow: 
    0 0 15px rgba(0, 219, 255, 1),
    0 0 30px rgba(0, 219, 255, 0.7),
    0 0 50px rgba(0, 219, 255, 0.4);
}

/* 科技感装饰线条（保留） */
.tech-decoration {
  position: absolute;
  bottom: 0;
  left: 0;
  width: 100%;
  height: 1px;
  animation: shimmer 3s infinite linear;
  background: linear-gradient(90deg, transparent, #00dbff, transparent);
}

/* 装饰线条闪烁动画 */
@keyframes shimmer {
  0% {
    background-position: -100% 0;
  }
  100% {
    background-position: 100% 0;
  }
}

/* 响应式适配 - 同步调整所有尺寸 */
@media (max-width: 480px) {
  .count {
    font-size: 32px;
  }
  
  .title {
    font-size: 12px;
  }
  
  .user-icon {
    font-size: 38px; /* 响应式下仍保持更大图标 */
  }
  
  .icon-wrapper {
    width: 50px;
    height: 50px;
  }

  .user-count-container {
    gap: 10px; /* 响应式下同步缩小间距 */
    min-height: 80px; /* 响应式下降低高度 */
  }
}
</style>