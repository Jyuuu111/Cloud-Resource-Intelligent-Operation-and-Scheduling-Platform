<template>
  <div class="stat-card" :class="`tone-${tone}`">
    <div class="stat-card__top">
      <span class="stat-card__label">{{ label }}</span>
      <AppIcon v-if="icon" :name="icon" :size="14" class="stat-card__icon" />
    </div>
    <div class="stat-card__value">
      <span class="num">{{ display }}</span>
      <span v-if="unit" class="stat-card__unit">{{ unit }}</span>
    </div>
    <div class="stat-card__foot">
      <span v-if="delta" class="stat-card__delta" :class="{ up: deltaTone === 'up', down: deltaTone === 'down' }">
        {{ delta }}
      </span>
      <span v-if="hint" class="stat-card__hint">{{ hint }}</span>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import AppIcon from './AppIcon.vue'

const props = defineProps({
  label: { type: String, required: true },
  value: { type: [Number, String], default: 0 },
  unit: { type: String, default: '' },
  icon: { type: String, default: '' },
  delta: { type: String, default: '' },
  deltaTone: { type: String, default: 'up' }, // up | down
  hint: { type: String, default: '' },
  tone: { type: String, default: 'cyan' }, // cyan | blue | ok | warn | danger
  precision: { type: Number, default: 0 }
})

const display = computed(() => {
  if (typeof props.value !== 'number') return props.value
  return props.precision > 0
    ? props.value.toFixed(props.precision)
    : props.value.toLocaleString('zh-CN')
})
</script>

<style scoped>
.stat-card {
  position: relative;
  padding: var(--sp-2) var(--sp-3) var(--sp-2) calc(var(--sp-3) + 6px);
  border: 1px solid var(--line-base);
  border-radius: var(--r-sm);
  background: linear-gradient(135deg, rgba(26, 39, 74, 0.9), rgba(17, 27, 53, 0.75));
  overflow: hidden;
  transition: transform 0.25s ease, border-color 0.25s ease, box-shadow 0.25s ease;
}

.stat-card::before {
  content: '';
  position: absolute;
  left: 0;
  top: 12%;
  width: 2px;
  height: 76%;
  border-radius: 2px;
  background: var(--tone-color);
  box-shadow: 0 0 10px var(--tone-color);
}

.stat-card:hover {
  transform: translateY(-2px);
  border-color: var(--line-cyan-strong);
  box-shadow: 0 6px 16px rgba(4, 10, 22, 0.6);
}

.stat-card__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--sp-2);
}

.stat-card__label {
  font-size: var(--fs-xs);
  letter-spacing: 0.5px;
  color: var(--t-2);
}

.stat-card__icon {
  color: var(--tone-color);
  opacity: 0.85;
}

.stat-card__value {
  display: flex;
  align-items: baseline;
  gap: 4px;
  margin-top: 2px;
}

.stat-card__value .num {
  font-size: var(--fs-xl);
  font-weight: 700;
  line-height: 1.15;
  color: var(--tone-color);
  text-shadow: 0 0 10px var(--tone-shadow);
}

.stat-card__unit {
  font-size: var(--fs-xs);
  color: var(--t-3);
}

.stat-card__foot {
  display: flex;
  align-items: center;
  gap: var(--sp-2);
  min-height: 14px;
  font-size: var(--fs-xs);
  color: var(--t-3);
}

.stat-card__delta.up {
  color: var(--c-danger);
}

.stat-card__delta.down {
  color: var(--c-ok);
}

.tone-cyan {
  --tone-color: var(--c-cyan);
  --tone-shadow: rgba(0, 247, 255, 0.45);
}

.tone-blue {
  --tone-color: var(--c-blue-soft);
  --tone-shadow: rgba(66, 133, 244, 0.45);
}

.tone-ok {
  --tone-color: var(--c-ok);
  --tone-shadow: rgba(46, 230, 168, 0.4);
}

.tone-warn {
  --tone-color: var(--c-warn);
  --tone-shadow: rgba(251, 191, 36, 0.4);
}

.tone-danger {
  --tone-color: var(--c-danger);
  --tone-shadow: rgba(255, 107, 129, 0.4);
}
</style>
