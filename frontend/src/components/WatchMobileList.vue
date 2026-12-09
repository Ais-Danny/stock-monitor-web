<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import Sparkline from './Sparkline.vue'
import { useQuotesStore } from '@/stores/quotes'
import type { WatchRow } from '@/types/ui'
import { clamp, fmtAmount, fmtPct, fmtPrice, tone } from '@/utils/format'

const props = defineProps<{
  rows: WatchRow[]
  reorderEnabled: boolean
}>()

const emit = defineEmits<{
  (e: 'open', code: string, name: string): void
  (e: 'remove', code: string): void
  (e: 'reorder', codes: string[]): void
  (e: 'reorder-blocked'): void
}>()

const quotes = useQuotesStore()
const listEl = ref<HTMLElement | null>(null)
const localRows = ref<WatchRow[]>([])
const dragging = ref(false)
const dragIndex = ref(-1)
const dragOffsetY = ref(0)
const swipeRow = ref(-1)
const swipeDx = ref(0)
const openRow = ref('')
const openSide = ref<'left' | 'right' | ''>('')

type GestureMode = 'idle' | 'pending' | 'swipe' | 'drag' | 'scroll' | 'blocked'
let mode: GestureMode = 'idle'
let pressIndex = -1
let startX = 0
let startY = 0
let lastY = 0
let pressTimer: number | undefined
let itemHeight = 92
let swipeCode = ''
let swipeStartOffset = 0
let moved = false
let gesturePointerId = -1

const SWIPE_MAX = 96
const SWIPE_OPEN = 88
const SWIPE_THRESHOLD = 44
const LONG_PRESS_MS = 420

watch(
  () => props.rows,
  (rows) => {
    if (!dragging.value) localRows.value = [...rows]
  },
  { immediate: true },
)

onMounted(() => {
  const el = listEl.value
  el?.addEventListener('touchmove', onTouchMove, { passive: false })
  el?.addEventListener('contextmenu', preventContext)
  window.addEventListener('pointermove', onPointerMove, { passive: false })
  window.addEventListener('pointerup', onPointerUp)
  window.addEventListener('pointercancel', onPointerCancel)
})

onBeforeUnmount(() => {
  clearPressTimer()
  const el = listEl.value
  el?.removeEventListener('touchmove', onTouchMove)
  el?.removeEventListener('contextmenu', preventContext)
  window.removeEventListener('pointermove', onPointerMove)
  window.removeEventListener('pointerup', onPointerUp)
  window.removeEventListener('pointercancel', onPointerCancel)
  document.body.style.userSelect = ''
})

function preventContext(e: Event) {
  e.preventDefault()
}

function onTouchMove(e: TouchEvent) {
  if (mode === 'drag' || mode === 'swipe') e.preventDefault()
}

function clearPressTimer() {
  if (pressTimer) {
    window.clearTimeout(pressTimer)
    pressTimer = undefined
  }
}

function onPointerDown(index: number, event: PointerEvent) {
  if (event.pointerType === 'mouse' && event.button !== 0) return
  if (dragging.value || mode !== 'idle') return
  clearPressTimer()
  mode = 'pending'
  gesturePointerId = event.pointerId
  pressIndex = index
  moved = false
  startX = event.clientX
  startY = event.clientY
  const row = localRows.value[index]
  if (openRow.value && openRow.value !== row?.prefixed) closeSwipe()
  pressTimer = window.setTimeout(() => {
    if (mode !== 'pending') return
    if (!props.reorderEnabled) {
      mode = 'blocked'
      emit('reorder-blocked')
      return
    }
    startDrag(index)
  }, LONG_PRESS_MS)
}

function startDrag(index: number) {
  mode = 'drag'
  dragging.value = true
  dragIndex.value = index
  dragOffsetY.value = 0
  lastY = startY
  localRows.value = [...props.rows]
  const first = listEl.value?.querySelector('.swipe-item') as HTMLElement | null
  itemHeight = first ? first.offsetHeight + 8 : 92
  closeSwipe()
  document.body.style.userSelect = 'none'
  navigator.vibrate?.(12)
}

function onPointerMove(event: PointerEvent) {
  if (gesturePointerId !== -1 && event.pointerId !== gesturePointerId) return
  if (mode === 'idle' || mode === 'blocked') return
  const dx = event.clientX - startX
  const dy = event.clientY - startY

  if (mode === 'pending') {
    if (Math.abs(dx) > 8 && Math.abs(dx) > Math.abs(dy)) {
      mode = 'swipe'
      clearPressTimer()
      swipeRow.value = pressIndex
      swipeCode = localRows.value[pressIndex]?.prefixed ?? ''
      swipeStartOffset =
        openRow.value === swipeCode ? (openSide.value === 'left' ? SWIPE_OPEN : -SWIPE_OPEN) : 0
      closeSwipe()
      swipeDx.value = clamp(swipeStartOffset + dx, -SWIPE_MAX, SWIPE_MAX)
      moved = true
      event.preventDefault()
    } else if (Math.abs(dy) > 8) {
      mode = 'scroll'
      clearPressTimer()
    }
    return
  }

  if (mode === 'swipe') {
    swipeDx.value = clamp(swipeStartOffset + dx, -SWIPE_MAX, SWIPE_MAX)
    event.preventDefault()
    return
  }

  if (mode === 'drag') {
    const deltaY = event.clientY - lastY
    lastY = event.clientY
    const edge = 90
    let scrollDelta = 0
    if (event.clientY < edge) scrollDelta = -12
    else if (event.clientY > window.innerHeight - edge) scrollDelta = 12
    if (scrollDelta) {
      window.scrollBy(0, scrollDelta)
      dragOffsetY.value += scrollDelta
    }
    dragOffsetY.value += deltaY
    const center = dragIndex.value * itemHeight + itemHeight / 2 + dragOffsetY.value
    const target = clamp(
      Math.floor(center / itemHeight),
      0,
      localRows.value.length - 1,
    )
    if (target !== dragIndex.value) {
      const old = dragIndex.value
      const arr = [...localRows.value]
      const [movedRow] = arr.splice(old, 1)
      arr.splice(target, 0, movedRow)
      localRows.value = arr
      dragIndex.value = target
      dragOffsetY.value -= (target - old) * itemHeight
    }
    event.preventDefault()
  }
}

function onPointerUp(event: PointerEvent) {
  if (gesturePointerId !== -1 && event.pointerId !== gesturePointerId) return
  clearPressTimer()
  const previousMode = mode
  mode = 'idle'
  gesturePointerId = -1

  if (previousMode === 'drag') {
    const next = localRows.value.map((row) => row.prefixed)
    const previous = props.rows.map((row) => row.prefixed)
    dragging.value = false
    dragIndex.value = -1
    dragOffsetY.value = 0
    document.body.style.userSelect = ''
    if (next.join('|') !== previous.join('|')) emit('reorder', next)
    return
  }

  if (previousMode === 'swipe') {
    if (Math.abs(swipeDx.value) >= SWIPE_THRESHOLD && swipeCode) {
      openRow.value = swipeCode
      openSide.value = swipeDx.value < 0 ? 'right' : 'left'
    } else {
      closeSwipe()
    }
    swipeRow.value = -1
    swipeDx.value = 0
    return
  }

  if (previousMode === 'pending' && !moved) {
    if (openRow.value) {
      closeSwipe()
      return
    }
    const row = localRows.value[pressIndex]
    if (row) emit('open', row.prefixed, row.name)
  }
}

function onPointerCancel(event: PointerEvent) {
  if (gesturePointerId !== -1 && event.pointerId !== gesturePointerId) return
  clearPressTimer()
  gesturePointerId = -1
  if (dragging.value) {
    dragging.value = false
    dragIndex.value = -1
    dragOffsetY.value = 0
    localRows.value = [...props.rows]
    document.body.style.userSelect = ''
  }
  swipeRow.value = -1
  swipeDx.value = 0
  mode = 'idle'
}

function closeSwipe() {
  openRow.value = ''
  openSide.value = ''
}

function onDelete(row: WatchRow) {
  closeSwipe()
  emit('remove', row.prefixed)
}

function cardStyle(row: WatchRow, index: number): Record<string, string> {
  if (dragging.value && index === dragIndex.value) {
    return {
      transform: `translateY(${dragOffsetY.value}px) scale(1.02)`,
      transition: 'none',
    }
  }
  if (swipeRow.value === index) {
    return { transform: `translateX(${swipeDx.value}px)`, transition: 'none' }
  }
  if (openRow.value === row.prefixed) {
    return {
      transform: `translateX(${openSide.value === 'left' ? SWIPE_OPEN : -SWIPE_OPEN}px)`,
    }
  }
  return {}
}

function pctTone(row: WatchRow): string {
  return row.quote ? tone(row.quote.change_percent) : 'flat'
}

function distInfo(row: WatchRow): { text: string; tone: string } {
  const q = row.quote
  if (!q || q.limit_up <= 0) return { text: '—', tone: 'muted' }
  if (q.is_limit_up) return { text: '封板', tone: 'gold' }
  const text = `${q.pct_to_limit_up.toFixed(2)}%`
  return { text, tone: q.pct_to_limit_up < 3 ? 'orange' : 'dim' }
}

function turnoverText(row: WatchRow): string {
  return row.quote ? `${row.quote.turnover_rate.toFixed(2)}%` : '—'
}

function volrText(row: WatchRow): string {
  return row.quote ? row.quote.volume_ratio.toFixed(2) : '—'
}

function amountText(row: WatchRow): string {
  return row.quote ? fmtAmount(row.quote.amount) : '—'
}

function priceOf(row: WatchRow): string {
  return row.quote ? fmtPrice(row.quote.now) : '—'
}

function pctOf(row: WatchRow): string {
  return row.quote ? fmtPct(row.quote.change_percent) : '—'
}

function meterWidth(row: WatchRow): string {
  return `${row.quote ? Math.min(100, Math.abs(row.quote.change_percent) * 10) : 0}%`
}

function rowClass(row: WatchRow): Record<string, boolean> {
  return {
    'row-up': !!row.quote?.is_limit_up,
    'row-down': !!row.quote?.is_limit_down,
    'row-dragging': dragging.value && localRows.value[dragIndex.value]?.prefixed === row.prefixed,
    'row-open': openRow.value === row.prefixed,
  }
}

const draggingCode = computed(() => localRows.value[dragIndex.value]?.prefixed ?? '')
</script>

<template>
  <div ref="listEl" class="mobile-watch-list" @contextmenu.prevent>
    <div
      v-for="(row, index) in localRows"
      :key="row.prefixed"
      class="swipe-item"
      :class="{ 'is-dragging': dragging && row.prefixed === draggingCode }"
    >
      <button class="swipe-delete left" type="button" @pointerdown.stop @click.stop="onDelete(row)">
        删除
      </button>

      <div
        class="swipe-card"
        :class="rowClass(row)"
        :style="cardStyle(row, index)"
        @pointerdown="onPointerDown(index, $event)"
      >
        <div class="card-left">
          <div class="card-line1">
            <span class="name">{{ row.name }}</span>
            <span class="code num">{{ row.code }}</span>
            <span v-if="row.tag" class="tag" :class="`tag-${row.tag.tone}`">{{ row.tag.text }}</span>
          </div>
          <div class="card-line2">
            <span>换手 <b class="num">{{ turnoverText(row) }}</b></span>
            <span>量比 <b class="num">{{ volrText(row) }}</b></span>
            <span :class="distInfo(row).tone">
              距涨停 <b class="num">{{ distInfo(row).text }}</b>
            </span>
          </div>
          <div class="meter" :class="pctTone(row)">
            <i :style="{ width: meterWidth(row) }" />
          </div>
        </div>

        <div class="card-right">
          <span class="price num" :class="pctTone(row)">{{ priceOf(row) }}</span>
          <span class="pct num" :class="pctTone(row)">{{ pctOf(row) }}</span>
          <span class="amount muted">成交 {{ amountText(row) }}</span>
          <Sparkline
            :data="quotes.historyOf(row.prefixed)"
            :width="56"
            :height="14"
            :tone="row.quote ? tone(row.quote.change_percent) : 'flat'"
          />
        </div>
      </div>

      <button class="swipe-delete right" type="button" @pointerdown.stop @click.stop="onDelete(row)">
        删除
      </button>
    </div>

    <div v-if="!localRows.length" class="empty-state">
      <div class="empty-icon">📋</div>
      <div>暂无自选股</div>
      <div class="muted">点击右上角搜索添加</div>
    </div>
  </div>
</template>

<style scoped>
.mobile-watch-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 10px 12px 14px;
  touch-action: pan-y;
  -webkit-touch-callout: none;
}

.swipe-item {
  position: relative;
  border-radius: 12px;
  overflow: hidden;
  touch-action: pan-y;
}

.swipe-item.is-dragging {
  overflow: visible;
  z-index: 20;
}
.swipe-item.is-dragging .swipe-delete {
  display: none;
}

.swipe-delete {
  position: absolute;
  top: 0;
  bottom: 0;
  width: 88px;
  border: none;
  background: linear-gradient(160deg, #ff5a6a, #d92e3f);
  color: #fff;
  font-size: 13px;
  font-weight: 700;
  letter-spacing: 1px;
  z-index: 1;
  cursor: pointer;
}
.swipe-delete.left {
  left: 0;
}
.swipe-delete.right {
  right: 0;
}
.swipe-delete:active {
  filter: brightness(1.08);
}

.swipe-card {
  position: relative;
  z-index: 2;
  display: flex;
  align-items: stretch;
  justify-content: space-between;
  gap: 10px;
  min-height: 88px;
  padding: 10px 13px;
  border-radius: 12px;
  border: 1px solid var(--border);
  background: linear-gradient(180deg, #17202e, #111824);
  box-shadow: 0 3px 10px rgba(0, 0, 0, 0.22);
  transition: transform 0.18s ease;
  will-change: transform;
  user-select: none;
  -webkit-user-select: none;
}
.swipe-card.row-up {
  border-color: rgba(244, 201, 107, 0.4);
  background: linear-gradient(180deg, rgba(244, 201, 107, 0.12), #111824 60%);
}
.swipe-card.row-down {
  border-color: rgba(24, 201, 138, 0.32);
}
.swipe-card.row-dragging {
  box-shadow: 0 16px 38px rgba(0, 0, 0, 0.55);
  border-color: var(--border-strong);
}

.card-left {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 5px;
}
.card-line1 {
  display: flex;
  align-items: center;
  gap: 7px;
  min-width: 0;
}
.name {
  font-size: 14px;
  font-weight: 700;
  color: var(--text);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 112px;
}
.code {
  font-size: 10.5px;
  color: var(--text-3);
}
.card-line2 {
  display: flex;
  align-items: center;
  gap: 9px;
  font-size: 10px;
  color: var(--text-3);
  white-space: nowrap;
}
.card-line2 b {
  color: var(--text-2);
  font-weight: 600;
}
.card-line2 .gold b {
  color: var(--gold);
}
.card-line2 .orange b {
  color: var(--orange);
}
.card-left .meter {
  height: 3px;
  margin-top: 1px;
}
.card-right {
  flex: 0 0 auto;
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  justify-content: center;
  gap: 1px;
  min-width: 74px;
}
.price {
  font-size: 17px;
  font-weight: 700;
  line-height: 1.1;
}
.pct {
  font-size: 11.5px;
  font-weight: 700;
}
.amount {
  font-size: 9.5px;
  white-space: nowrap;
}
</style>
