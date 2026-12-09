<script setup lang="ts">
import * as echarts from 'echarts'
import type { EChartsOption } from 'echarts'
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'

const props = withDefaults(
  defineProps<{ option: EChartsOption; height?: string }>(),
  { height: '360px' },
)

const el = ref<HTMLDivElement | null>(null)
let chart: echarts.ECharts | null = null
let observer: ResizeObserver | null = null

function render() {
  if (!el.value) return
  if (!chart) chart = echarts.init(el.value, undefined, { renderer: 'canvas' })
  // 行情每 2 秒刷新会重建 option；先记下用户缩放的 dataZoom 窗口，重绘后还原
  const previous = chart.getOption() as { dataZoom?: { start?: number; end?: number }[] } | undefined
  const zoom = previous?.dataZoom?.[0]
  chart.setOption(props.option, true)
  if (zoom && props.option.dataZoom) {
    chart.dispatchAction({
      type: 'dataZoom',
      start: zoom.start ?? 0,
      end: zoom.end ?? 100,
    })
  }
}

function resize() {
  chart?.resize()
}

watch(
  () => props.option,
  () => nextTick(render),
)

onMounted(() => {
  render()
  if (el.value) {
    observer = new ResizeObserver(() => resize())
    observer.observe(el.value)
  }
  window.addEventListener('resize', resize)
})

onBeforeUnmount(() => {
  observer?.disconnect()
  observer = null
  window.removeEventListener('resize', resize)
  chart?.dispose()
  chart = null
})
</script>

<template>
  <div ref="el" class="base-chart" :style="{ height }" />
</template>

<style scoped>
.base-chart {
  width: 100%;
  min-height: 160px;
}
</style>
