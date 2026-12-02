<template>
  <span class="tech-tag" :class="`tone-${tone}`">
    <i v-if="dot" class="tech-tag__dot" aria-hidden="true"></i>
    <slot>{{ text }}</slot>
  </span>
</template>

<script setup>
defineProps({
  text: { type: [String, Number], default: '' },
  tone: { type: String, default: 'cyan' }, // cyan | blue | ok | warn | danger | muted
  dot: { type: Boolean, default: true }
})
</script>

<style scoped>
.tech-tag {
  --tag-color: var(--c-cyan);
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 1px 8px;
  font-size: var(--fs-xs);
  line-height: 18px;
  color: var(--tag-color);
  border: 1px solid var(--tag-color);
  border-radius: 10px;
  background: var(--tag-bg, rgba(0, 247, 255, 0.08));
  white-space: nowrap;
}

.tech-tag__dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--tag-color);
  box-shadow: 0 0 6px var(--tag-color);
}

.tone-cyan {
  --tag-color: var(--c-cyan);
  --tag-bg: rgba(0, 247, 255, 0.08);
}

.tone-blue {
  --tag-color: var(--c-blue-soft);
  --tag-bg: rgba(66, 133, 244, 0.12);
}

.tone-ok {
  --tag-color: var(--c-ok);
  --tag-bg: rgba(46, 230, 168, 0.1);
}

.tone-warn {
  --tag-color: var(--c-warn);
  --tag-bg: rgba(251, 191, 36, 0.1);
}

.tone-danger {
  --tag-color: var(--c-danger);
  --tag-bg: rgba(255, 107, 129, 0.12);
}

.tone-muted {
  --tag-color: var(--t-3);
  --tag-bg: rgba(109, 134, 173, 0.1);
}
</style>
