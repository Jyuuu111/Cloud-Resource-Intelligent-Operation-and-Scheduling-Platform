<template>
  <div class="stat-strip" :style="{ gridTemplateColumns: `repeat(${columns}, minmax(0, 1fr))` }">
    <StatCard v-for="item in items" :key="item.label" v-bind="item" />
  </div>
</template>

<script setup>
import StatCard from './StatCard.vue'

defineProps({
  items: { type: Array, default: () => [] },
  columns: { type: Number, default: 4 }
})
</script>

<style scoped>
.stat-strip {
  display: grid;
  gap: var(--sp-2);
  width: 100%;
}
</style>
