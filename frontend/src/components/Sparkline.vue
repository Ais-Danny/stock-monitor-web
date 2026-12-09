<script setup lang="ts">
import { computed } from 'vue'
import type { Tone } from '@/utils/format'

const props = withDefaults(
  defineProps<{
    data: number[]
    width?: number
    height?: number
    tone?: Tone
  }>(),
  { width: 72, height: 24, tone: undefined },
)

const W = computed(() => props.width)
const H = computed(() => props.height)
const pad = 2

const geometry = computed(() => {
  const values = props.data.filter((v) => Number.isFinite(v))
  if (values.length < 2) return null
  const min = Math.min(...values)
  const max = Math.max(...values)
  const span = max - min || 1
  const stepX = (W.value - pad * 2) / (values.length - 1)
  const points = values.map((v, i) => {
    const x = pad + i * stepX
    const y = pad + (H.value - pad * 2) * (1 - (v - min) / span)
    return [x, y] as const
  })
  const line = points.map(([x, y], i) => `${i === 0 ? 'M' : 'L'}${x.toFixed(1)},${y.toFixed(1)}`).join(' ')
  const area = `${line} L${points[points.length - 1][0].toFixed(1)},${H.value - pad} L${points[0][0].toFixed(1)},${H.value - pad} Z`
  return { line, area }
})

const color = computed(() => {
  if (props.tone === 'up') return 'var(--up)'
  if (props.tone === 'down') return 'var(--down)'
  if (props.data.length >= 2) {
    return props.data[props.data.length - 1] >= props.data[0] ? 'var(--up)' : 'var(--down)'
  }
  return 'var(--flat)'
})

const gradId = `spark-${Math.random().toString(36).slice(2, 9)}`
</script>

<template>
  <svg v-if="geometry" :width="W" :height="H" :viewBox="`0 0 ${W} ${H}`" class="sparkline">
    <defs>
      <linearGradient :id="gradId" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" :stop-color="color" stop-opacity="0.26" />
        <stop offset="100%" :stop-color="color" stop-opacity="0" />
      </linearGradient>
    </defs>
    <path :d="geometry.area" :fill="`url(#${gradId})`" />
    <path :d="geometry.line" fill="none" :stroke="color" stroke-width="1.4" stroke-linejoin="round" />
  </svg>
  <svg v-else :width="W" :height="H" :viewBox="`0 0 ${W} ${H}`" class="sparkline">
    <line :x1="pad" :y1="H / 2" :x2="W - pad" :y2="H / 2" stroke="var(--border-strong)" stroke-dasharray="2 3" />
  </svg>
</template>

<style scoped>
.sparkline {
  display: block;
  overflow: visible;
}
</style>
