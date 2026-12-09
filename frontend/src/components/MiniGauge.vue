<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{
    value: number | null
    label: string
    hint?: string
    tone?: 'up' | 'down' | 'gold' | 'blue' | 'orange'
    size?: number
  }>(),
  { hint: '', tone: 'blue', size: 92 },
)

const percent = computed(() => {
  if (props.value === null || !Number.isFinite(props.value)) return 0
  return Math.min(100, Math.max(0, props.value))
})
const display = computed(() =>
  props.value === null ? '—' : `${props.value.toFixed(1)}%`,
)
const colorMap = {
  up: 'var(--up)',
  down: 'var(--down)',
  gold: 'var(--gold)',
  blue: 'var(--blue)',
  orange: 'var(--orange)',
}
const color = computed(() => colorMap[props.tone])
const ringStyle = computed(() => ({
  width: `${props.size}px`,
  height: `${props.size}px`,
  background: `conic-gradient(${color.value} ${percent.value * 3.6}deg, rgba(255,255,255,0.07) 0deg)`,
}))
</script>

<template>
  <div class="gauge">
    <div class="ring" :style="ringStyle">
      <div class="ring-inner">
        <strong class="num" :style="{ color }">{{ display }}</strong>
        <span>{{ label }}</span>
      </div>
    </div>
    <div v-if="hint" class="gauge-hint">{{ hint }}</div>
  </div>
</template>

<style scoped>
.gauge {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
}
.ring {
  border-radius: 50%;
  display: grid;
  place-items: center;
  position: relative;
  transition: background 0.5s ease;
}
.ring::before {
  content: '';
  position: absolute;
  inset: 0;
  border-radius: 50%;
  box-shadow: inset 0 0 20px rgba(0, 0, 0, 0.35);
}
.ring-inner {
  width: calc(100% - 16px);
  height: calc(100% - 16px);
  border-radius: 50%;
  background: #0d131e;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 2px;
  text-align: center;
  z-index: 1;
}
.ring-inner strong {
  font-size: 18px;
  line-height: 1;
}
.ring-inner span {
  color: var(--text-3);
  font-size: 10.5px;
  font-weight: 600;
}
.gauge-hint {
  color: var(--text-3);
  font-size: 11px;
  text-align: center;
}
</style>
