<template>
  <section class="tech-panel" :class="{ 'is-flush': flush }">
    <header v-if="title || $slots.actions" class="tech-panel__head">
      <div class="tech-panel__title">
        <span class="tech-panel__mark" aria-hidden="true"></span>
        <h3>{{ title }}</h3>
        <span v-if="hint" class="tech-panel__hint">{{ hint }}</span>
      </div>
      <div v-if="$slots.actions" class="tech-panel__actions">
        <slot name="actions" />
      </div>
    </header>
    <div class="tech-panel__body">
      <slot />
    </div>
  </section>
</template>

<script setup>
/**
 * TechPanel —— 所有业务区块的统一外壳
 * 把原工程里「每个 view 手写一遍 title-icon + title-text + 下划线」的重复结构收敛到这里。
 * 只负责外观与插槽，不持有任何业务状态。
 */
defineProps({
  title: { type: String, default: '' },
  hint: { type: String, default: '' },
  /** 内容区去掉内边距（图表类区块通常需要） */
  flush: { type: Boolean, default: false }
})
</script>

<style scoped>
.tech-panel {
  position: relative;
  display: flex;
  flex-direction: column;
  min-height: 0;
  min-width: 0;
  padding: 0 var(--sp-3) var(--sp-2);
  border: 1px solid var(--line-cyan);
  border-radius: var(--r-md);
  background:
    linear-gradient(180deg, rgba(26, 39, 74, 0.94) 0%, rgba(17, 27, 53, 0.94) 100%);
  box-shadow:
    inset 0 0 24px rgba(0, 191, 255, 0.06),
    0 6px 18px rgba(5, 12, 26, 0.55);
  overflow: hidden;
  transition: border-color 0.3s ease, box-shadow 0.3s ease;
}

.tech-panel:hover {
  border-color: var(--line-cyan-strong);
  box-shadow:
    inset 0 0 28px rgba(0, 191, 255, 0.1),
    0 8px 22px rgba(5, 12, 26, 0.6),
    0 0 18px rgba(0, 191, 255, 0.12);
}

/* 顶部一道青蓝流光 */
.tech-panel::before {
  content: '';
  position: absolute;
  top: 0;
  left: 8%;
  width: 84%;
  height: 1px;
  background: linear-gradient(90deg, transparent, var(--c-cyan), transparent);
  opacity: 0.65;
}

/* 右下角科技切角 */
.tech-panel::after {
  content: '';
  position: absolute;
  right: 6px;
  bottom: 6px;
  width: 14px;
  height: 14px;
  border-right: 1px solid var(--line-cyan-strong);
  border-bottom: 1px solid var(--line-cyan-strong);
  pointer-events: none;
}

.tech-panel__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--sp-3);
  padding: var(--sp-2) 0 var(--sp-2);
  flex: 0 0 auto;
}

.tech-panel__title {
  display: flex;
  align-items: baseline;
  gap: var(--sp-2);
  min-width: 0;
}

.tech-panel__mark {
  width: 3px;
  height: 14px;
  border-radius: 2px;
  background: linear-gradient(180deg, var(--c-cyan), var(--c-blue));
  box-shadow: var(--glow-cyan);
  transform: translateY(1px);
}

.tech-panel__title h3 {
  margin: 0;
  font-size: var(--fs-md);
  font-weight: 600;
  letter-spacing: 1px;
  color: var(--c-cyan);
  text-shadow: var(--glow-text);
  white-space: nowrap;
}

.tech-panel__hint {
  font-size: var(--fs-xs);
  color: var(--t-3);
  white-space: nowrap;
}

.tech-panel__actions {
  display: flex;
  align-items: center;
  gap: var(--sp-2);
  flex: 0 0 auto;
}

.tech-panel__body {
  position: relative;
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  padding-bottom: var(--sp-1);
}

.is-flush .tech-panel__body {
  padding: 0;
}
</style>
