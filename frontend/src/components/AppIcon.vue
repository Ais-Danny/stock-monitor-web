<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{ name: string; size?: number; strokeWidth?: number }>(),
  { size: 18, strokeWidth: 1.8 },
)

const paths: Record<string, string[]> = {
  star: ['M12 3.6l2.6 5.3 5.8.8-4.2 4.1 1 5.8-5.2-2.7-5.2 2.7 1-5.8-4.2-4.1 5.8-.8L12 3.6z'],
  layers: ['M12 3.5l8.5 4.6-8.5 4.6-8.5-4.6L12 3.5z', 'M3.5 12.4l8.5 4.6 8.5-4.6', 'M3.5 17l8.5 4.5 8.5-4.5'],
  clock: ['M12 3.2a8.8 8.8 0 1 0 0 17.6 8.8 8.8 0 0 0 0-17.6z', 'M12 7.4v5.1l3.2 2'],
  archive: ['M4 6.5h16v13H4z', 'M3 3.5h18v3H3z', 'M9 11h6'],
  activity: ['M3 12h4l2.2-6 4.2 12 2.2-6H21'],
  zap: ['M13 2.5L4.5 14H10l-1 8 8.5-11.5H12l1-8z'],
  search: ['M10.7 4a6.7 6.7 0 1 0 0 13.4 6.7 6.7 0 0 0 0-13.4z', 'M15.6 15.6L21 21'],
  refresh: ['M20.5 12a8.5 8.5 0 1 1-2.5-6', 'M20.8 3.5v6h-6'],
  close: ['M6 6l12 12', 'M18 6L6 18'],
  chevron: ['M6 9l6 6 6-6'],
  trash: ['M4 7h16', 'M9.5 7V4h5v3', 'M6.5 7l.9 13h9.2l.9-13', 'M10 11v5.5', 'M14 11v5.5'],
  plus: ['M12 5v14', 'M5 12h14'],
  external: ['M14 4h6v6', 'M20 4l-8.5 8.5', 'M18.5 13.5V20H4V5.5h6.5'],
  arrowUp: ['M12 19V5', 'M6 11l6-6 6 6'],
  arrowDown: ['M12 5v14', 'M6 13l6 6 6-6'],
  drag: ['M9 6h.01', 'M15 6h.01', 'M9 12h.01', 'M15 12h.01', 'M9 18h.01', 'M15 18h.01'],
  filter: ['M3.5 5h17l-6.5 7.5V20l-4-2v-5.5L3.5 5z'],
  download: ['M12 4v11', 'M7 10l5 5 5-5', 'M5 20h14'],
  upload: ['M12 20V9', 'M7 14l5-5 5 5', 'M5 4h14'],
  menu: ['M4 7h16', 'M4 12h16', 'M4 17h16'],
  info: ['M12 3.2a8.8 8.8 0 1 0 0 17.6 8.8 8.8 0 0 0 0-17.6z', 'M12 10.5v6', 'M12 7.2h.01'],
  check: ['M5 12.5l4.5 4.5L19 7.5'],
  warning: ['M12 3.5L2.8 20h18.4L12 3.5z', 'M12 9.5v5', 'M12 17.5h.01'],
  fire: ['M12 3c1 3.5 4 4.8 4 8a4 4 0 0 1-8 0c0-1.6.7-2.7 1.5-3.8.4 1.2 1 1.8 1.7 2.1C11.4 7.5 11 5.4 12 3z', 'M12 21a7 7 0 0 0 7-7c0-1.7-.5-3-1.3-4.3'],
  chart: ['M4 20V4', 'M4 20h16', 'M7.5 15l3.5-4 3 2.5 4.5-6'],
  users: [
    'M16.5 20v-1.6a4 4 0 0 0-4-4h-5a4 4 0 0 0-4 4V20',
    'M10 11a3.6 3.6 0 1 0 0-7.2 3.6 3.6 0 0 0 0 7.2z',
    'M17 11.2a3 3 0 1 0 0-6',
    'M21 20v-1.4a3.6 3.6 0 0 0-2.7-3.5',
  ],
  logout: ['M15 4h4v16h-4', 'M10 8l4 4-4 4', 'M14 12H3'],
  key: ['M14.5 4.5a4.5 4.5 0 1 1-4.2 6.1L4 17v3h3.2l1.3-1.3v-2.4h2.4l1.3-1.3A4.5 4.5 0 0 1 14.5 4.5z'],
}

const list = computed(() => paths[props.name] ?? paths.info)
</script>

<template>
  <svg
    :width="size"
    :height="size"
    viewBox="0 0 24 24"
    fill="none"
    :stroke-width="strokeWidth"
    stroke="currentColor"
    stroke-linecap="round"
    stroke-linejoin="round"
    aria-hidden="true"
  >
    <path v-for="(d, i) in list" :key="i" :d="d" />
  </svg>
</template>
