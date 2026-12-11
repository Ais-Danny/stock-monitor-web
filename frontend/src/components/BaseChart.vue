<script setup lang="ts">
// 按需引入 ECharts：只注册本应用实际用到的图表与组件，
// 避免整包 echarts 进入主 chunk（分时/K线/情绪周期用到 line、bar、candlestick）。
import * as echarts from 'echarts/core'
import { BarChart, CandlestickChart, LineChart } from 'echarts/charts'
import {
  AxisPointerComponent,
  DataZoomComponent,
  GraphicComponent,
  GridComponent,
  LegendComponent,
  MarkLineComponent,
  TooltipComponent,
} from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import type { EChartsOption } from 'echarts'
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'

echarts.use([
  LineChart,
  BarChart,
  CandlestickChart,
  GridComponent,
  TooltipComponent,
  LegendComponent,
  DataZoomComponent,
  MarkLineComponent,
  GraphicComponent,
  AxisPointerComponent,
  CanvasRenderer,
])

const props = withDefaults(
  defineProps<{ option: EChartsOption; height?: string }>(),
  { height: '360px' },
)

const el = ref<HTMLDivElement | null>(null)
let chart: ReturnType<typeof echarts.init> | null = null
let observer: ResizeObserver | null = null
let rafId = 0
let renderQueued = false
let resizeQueued = false
let pendingRender = false
let lastSignature = ''

/**
 * 结构签名：序列类型/名称/markLine 有无、坐标系与 dataZoom/graphic 构成。
 * 签名不变时只更新数据（merge + lazyUpdate），签名变化才整图重建，
 * 避免行情每 2 秒刷新都 notMerge 全量重绘。
 */
function structureSignature(option: EChartsOption): string {
  const series = Array.isArray(option.series) ? option.series : []
  const seriesKey = series
    .map((item) => {
      const s = item as { type?: string; name?: string; markLine?: unknown }
      return `${s.type ?? ''}:${s.name ?? ''}:${s.markLine ? 1 : 0}`
    })
    .join('|')
  const count = (value: unknown) => (Array.isArray(value) ? value.length : value ? 1 : 0)
  return [
    seriesKey,
    count(option.grid),
    count(option.xAxis),
    count(option.yAxis),
    option.dataZoom ? 1 : 0,
    option.graphic ? 1 : 0,
    option.media ? 1 : 0,
  ].join('#')
}

function renderNow() {
  if (!el.value) return
  if (!chart) chart = echarts.init(el.value, undefined, { renderer: 'canvas' })
  // 行情每 2 秒刷新会重建 option；先记下用户缩放的 dataZoom 窗口，重绘后还原
  const previous = chart.getOption() as { dataZoom?: { start?: number; end?: number }[] } | undefined
  const zoom = previous?.dataZoom?.[0]
  const signature = structureSignature(props.option)
  if (signature === lastSignature) {
    chart.setOption(props.option, { notMerge: false, lazyUpdate: true })
  } else {
    chart.setOption(props.option, true)
    lastSignature = signature
  }
  if (zoom && props.option.dataZoom) {
    chart.dispatchAction({
      type: 'dataZoom',
      start: zoom.start ?? 0,
      end: zoom.end ?? 100,
    })
  }
}

function flushFrame() {
  rafId = 0
  if (resizeQueued) {
    resizeQueued = false
    chart?.resize()
  }
  if (renderQueued) {
    renderQueued = false
    renderNow()
  }
}

function queueFrame() {
  if (!rafId) rafId = window.requestAnimationFrame(flushFrame)
}

/** rAF 节流：同一帧内的多次 option 变化只重绘一次；页面隐藏时挂起，恢复可见后补绘一次。 */
function scheduleRender() {
  if (document.hidden) {
    pendingRender = true
    return
  }
  renderQueued = true
  queueFrame()
}

function scheduleResize() {
  resizeQueued = true
  queueFrame()
}

function onVisibilityChange() {
  if (document.hidden || !pendingRender) return
  pendingRender = false
  scheduleRender()
}

watch(
  () => props.option,
  () => scheduleRender(),
)

onMounted(() => {
  renderNow()
  if (el.value) {
    // ResizeObserver 已覆盖容器尺寸变化（含窗口缩放），无需再监听 window resize
    observer = new ResizeObserver(() => scheduleResize())
    observer.observe(el.value)
  }
  document.addEventListener('visibilitychange', onVisibilityChange)
})

onBeforeUnmount(() => {
  if (rafId) window.cancelAnimationFrame(rafId)
  rafId = 0
  observer?.disconnect()
  observer = null
  document.removeEventListener('visibilitychange', onVisibilityChange)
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
