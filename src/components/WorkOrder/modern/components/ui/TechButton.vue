<template>
  <button class="tech-btn" :class="[`variant-${variant}`, `size-${size}`]" :disabled="disabled || loading" type="button">
    <span v-if="loading" class="tech-btn__spinner" aria-hidden="true"></span>
    <AppIcon v-else-if="icon" :name="icon" :size="size === 'sm' ? 13 : 15" />
    <span v-if="$slots.default" class="tech-btn__text"><slot /></span>
  </button>
</template>

<script setup>
import AppIcon from './AppIcon.vue'

defineProps({
  variant: { type: String, default: 'ghost' }, // primary | ghost | danger
  size: { type: String, default: 'md' }, // sm | md
  icon: { type: String, default: '' },
  loading: { type: Boolean, default: false },
  disabled: { type: Boolean, default: false }
})
</script>

<style scoped>
.tech-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 0 var(--sp-3);
  height: 28px;
  font-size: var(--fs-sm);
  color: var(--t-1);
  border-radius: var(--r-sm);
  border: 1px solid var(--line-cyan);
  background: rgba(17, 40, 66, 0.6);
  transition: all 0.22s ease;
  white-space: nowrap;
}

.tech-btn:hover:not(:disabled) {
  color: #fff;
  border-color: var(--c-cyan);
  background: rgba(0, 191, 255, 0.14);
  box-shadow: 0 0 14px rgba(0, 191, 255, 0.25);
}

.tech-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.size-sm {
  height: 24px;
  padding: 0 var(--sp-2);
  font-size: var(--fs-xs);
}

.variant-primary {
  color: #eaf7ff;
  border-color: var(--c-blue);
  background: linear-gradient(135deg, rgba(27, 79, 216, 0.9), rgba(0, 191, 255, 0.65));
  box-shadow: 0 0 16px rgba(66, 133, 244, 0.35);
}

.variant-primary:hover:not(:disabled) {
  background: linear-gradient(135deg, rgba(40, 96, 240, 0.95), rgba(0, 210, 255, 0.75));
  box-shadow: 0 0 22px rgba(0, 191, 255, 0.45);
}

.variant-danger {
  color: var(--c-danger);
  border-color: rgba(255, 107, 129, 0.6);
  background: rgba(255, 107, 129, 0.1);
}

.tech-btn__spinner {
  width: 11px;
  height: 11px;
  border: 2px solid rgba(0, 191, 255, 0.3);
  border-top-color: var(--c-cyan);
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}
</style>
