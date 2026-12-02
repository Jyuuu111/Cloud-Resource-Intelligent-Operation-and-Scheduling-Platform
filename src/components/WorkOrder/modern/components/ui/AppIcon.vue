<template>
  <svg
    class="app-icon"
    :width="size"
    :height="size"
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    :stroke-width="strokeWidth"
    stroke-linecap="round"
    stroke-linejoin="round"
    aria-hidden="true"
  >
    <path v-for="(d, i) in paths" :key="i" :d="d" />
  </svg>
</template>

<script setup>
/**
 * 图标组件：内联 SVG，替代原工程的 Font Awesome，
 * 好处是不依赖外网字体、颜色跟随 currentColor、可随字号缩放。
 */
import { computed } from 'vue'

const ICONS = {
  home: ['M3.5 10.6 12 3.5l8.5 7.1V20a.6.6 0 0 1-.6.6h-4.7v-6h-6.4v6H4.1a.6.6 0 0 1-.6-.6z'],
  balance: [
    'M12 3.5v17',
    'M4.5 7h15',
    'M7.2 7 4 13.2a3.2 3.2 0 0 0 6.4 0z',
    'M16.8 7 20 13.2a3.2 3.2 0 0 1-6.4 0z'
  ],
  chart: ['M4 19.5h16', 'M6.5 16.2l3.8-4.6 3 2.8 4.9-6'],
  user: ['M12 11.4a3.6 3.6 0 1 0 0-7.2 3.6 3.6 0 0 0 0 7.2z', 'M4.8 20.5c0-3.6 3.2-5.8 7.2-5.8s7.2 2.2 7.2 5.8'],
  database: [
    'M12 8.2c3.9 0 7-1.3 7-2.9S15.9 2.4 12 2.4 5 3.7 5 5.3s3.1 2.9 7 2.9z',
    'M5 5.3v13.4c0 1.6 3.1 2.9 7 2.9s7-1.3 7-2.9V5.3',
    'M5 12c0 1.6 3.1 2.9 7 2.9s7-1.3 7-2.9'
  ],
  tasks: ['M4 6.5h9', 'M4 12h9', 'M4 17.5h6', 'M16.6 17.4l1.8 1.8 3-3.4'],
  clock: ['M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z', 'M12 7.2V12l3.2 1.9'],
  search: ['M11 17.2a6.2 6.2 0 1 0 0-12.4 6.2 6.2 0 0 0 0 12.4z', 'M15.6 15.6 20 20'],
  plus: ['M12 5v14', 'M5 12h14'],
  refresh: ['M20 12a8 8 0 1 1-2.4-5.7', 'M20 4.2v5.2h-5.2'],
  close: ['M6 6l12 12', 'M18 6L6 18'],
  chevronLeft: ['M14.5 5.5 8 12l6.5 6.5'],
  chevronRight: ['M9.5 5.5 16 12l-6.5 6.5'],
  alert: ['M12 3.8 21 20H3z', 'M12 10.2v4.2', 'M12 17.2h.01'],
  bolt: ['M13.2 2.8 5.4 13.6h4.9l-1 7.6 7.9-11h-5z'],
  eye: ['M2.5 12S6 6.2 12 6.2 21.5 12 21.5 12 18 17.8 12 17.8 2.5 12 2.5 12z', 'M12 14.6a2.6 2.6 0 1 0 0-5.2 2.6 2.6 0 0 0 0 5.2z'],
  edit: ['M4 20h4.2L20 8.2a1.6 1.6 0 0 0 0-2.3l-1.4-1.4a1.6 1.6 0 0 0-2.3 0L4.5 16.4z'],
  trash: ['M4.5 7h15', 'M9.5 7V4.8h5V7', 'M6.6 7l1 12.2h8.8L17.4 7'],
  calendar: ['M4.5 6.6h15v13.2h-15z', 'M8 3.6v4', 'M16 3.6v4', 'M4.5 11h15'],
  check: ['M5 12.8 9.6 17.4 19 8']
}

const props = defineProps({
  name: { type: String, required: true },
  size: { type: [Number, String], default: 16 },
  strokeWidth: { type: [Number, String], default: 1.6 }
})

const paths = computed(() => ICONS[props.name] || ICONS.chart)
</script>

<style scoped>
.app-icon {
  display: block;
  flex: 0 0 auto;
}
</style>
