<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import type { EChartsOption } from 'echarts'
import * as api from '@/api/client'
import type { KlineBar, KlinePeriod, MinutePoint, Trade } from '@/api/types'
import AppIcon from './AppIcon.vue'
import BaseChart from './BaseChart.vue'
import OrderBook from './OrderBook.vue'
import TradeTape from './TradeTape.vue'
import { usePolling } from '@/composables/usePolling'
import { useMediaQuery } from '@/composables/useMediaQuery'
import { useQuotesStore } from '@/stores/quotes'
import { useUiStore } from '@/stores/ui'
import { buildKlineOption, buildMinuteOption } from '@/utils/charts'
import {
  chinaDateString,
  fmtAmount,
  fmtPct,
  fmtPrice,
  fmtQuoteTime,
  fmtSigned,
  tone,
} from '@/utils/format'
import { effectiveInterval } from '@/utils/market'

type TabKey = 'minute' | KlinePeriod

const ui = useUiStore()
const quotes = useQuotesStore()
const target = ui.detail!

const fullCode = target.code
const code = fullCode.slice(2)
const marketPrefix = fullCode.slice(0, 2)
const marketName =
  marketPrefix === 'sh' ? '沪市' : marketPrefix === 'sz' ? '深市' : '北交所'

const ZOOM_OPTIONS = [60, 120, 240, 480]
const TABS: { key: TabKey; label: string; icon: string }[] = [
  { key: 'minute', label: '分时', icon: 'activity' },
  { key: 'day', label: '日K', icon: 'chart' },
  { key: 'min1', label: '1分', icon: 'clock' },
  { key: 'min5', label: '5分', icon: 'clock' },
]

const tab = ref<TabKey>('minute')
const zoom = ref(240)
const isMobile = useMediaQuery('(max-width: 860px)')
// 手机端默认展开，打开详情即可同时看到 K 线、五档盘口与最近成交
const mobileSideOpen = ref(isMobile.value)

const quote = computed(() => quotes.map[fullCode] ?? null)
const prevClose = computed(() => quote.value?.prev_close ?? 0)
const displayName = computed(() => quote.value?.name || target.name || code)
const priceTone = computed(() => (quote.value ? tone(quote.value.change_percent) : 'flat'))

const hasBook = computed(() => {
  const q = quote.value
  if (!q) return false
  return q.bid1 > 0 || [...q.bids, ...q.asks].some((level) => level.price > 0)
})

function statTone(value: number, reference: number): string {
  if (!value || !reference) return 'flat'
  if (value > reference) return 'up'
  if (value < reference) return 'down'
  return 'flat'
}

const headStats = computed(() => {
  const q = quote.value
  return [
    { label: '今开', value: q ? fmtPrice(q.open) : '—', cls: q ? statTone(q.open, q.prev_close) : 'flat' },
    { label: '最高', value: q ? fmtPrice(q.high) : '—', cls: q ? statTone(q.high, q.prev_close) : 'flat' },
    { label: '最低', value: q ? fmtPrice(q.low) : '—', cls: q ? statTone(q.low, q.prev_close) : 'flat' },
    { label: '昨收', value: q ? fmtPrice(q.prev_close) : '—', cls: 'dim' },
    { label: '换手率', value: q ? `${q.turnover_rate.toFixed(2)}%` : '—', cls: 'dim' },
    { label: '量比', value: q ? q.volume_ratio.toFixed(2) : '—', cls: 'dim' },
    { label: '成交额', value: q ? fmtAmount(q.amount) : '—', cls: 'dim' },
    { label: '振幅', value: q ? `${q.amplitude.toFixed(2)}%` : '—', cls: 'dim' },
    { label: '涨停价', value: q && q.limit_up > 0 ? fmtPrice(q.limit_up) : '—', cls: 'gold' },
    { label: '跌停价', value: q && q.limit_down > 0 ? fmtPrice(q.limit_down) : '—', cls: 'down' },
  ]
})

// ── 分时 + 逐笔 ──
const minutePoints = ref<MinutePoint[]>([])
const minuteLoaded = ref(false)
const trades = ref<Trade[]>([])

const { refresh: refreshLive, error: liveError } = usePolling(
  async () => {
    const [minuteRes, tradeRes] = await Promise.all([
      tab.value === 'minute' ? api.fetchMinute(fullCode) : Promise.resolve(null),
      api.fetchTrades(fullCode, 12),
    ])
    if (minuteRes?.points.length) minutePoints.value = minuteRes.points
    if (minuteRes) minuteLoaded.value = true
    if (tradeRes.trades !== null) trades.value = tradeRes.trades
  },
  () => effectiveInterval(3000),
)

// ── K 线 ──
const currentPeriod = computed<KlinePeriod>(() =>
  tab.value === 'minute' ? 'day' : (tab.value as KlinePeriod),
)
const currentKey = computed(() => `${currentPeriod.value}:${zoom.value}`)

const klineCache = ref<Record<string, KlineBar[]>>({})
const loadingMap = ref<Record<string, boolean>>({})
const errorMap = ref<Record<string, string>>({})

const klineLoading = computed(() => !!loadingMap.value[currentKey.value])
const klineError = computed(() => errorMap.value[currentKey.value] || '')

async function loadKline(force = false) {
  if (tab.value === 'minute') return
  const period = tab.value
  const limit = zoom.value
  const key = `${period}:${limit}`
  if (!force && (klineCache.value[key]?.length || loadingMap.value[key])) return
  loadingMap.value = { ...loadingMap.value, [key]: true }
  errorMap.value = { ...errorMap.value, [key]: '' }
  try {
    const res = await api.fetchKline(fullCode, period, Math.min(1000, limit * 3))
    klineCache.value = { ...klineCache.value, [key]: res.bars }
  } catch (e) {
    errorMap.value = {
      ...errorMap.value,
      [key]: e instanceof Error ? e.message : 'K线加载失败',
    }
  } finally {
    loadingMap.value = { ...loadingMap.value, [key]: false }
  }
}

watch([tab, zoom], () => {
  if (tab.value === 'minute') void refreshLive()
  else void loadKline()
})

const fullBars = computed<KlineBar[]>(() => {
  const bars = klineCache.value[currentKey.value] ?? []
  if (!bars.length) return []
  if (currentPeriod.value !== 'day') return bars

  const q = quote.value
  if (!q || q.open <= 0 || q.now <= 0) return bars

  const today = q.quote_time && q.quote_time.length >= 8
    ? `${q.quote_time.slice(0, 4)}-${q.quote_time.slice(4, 6)}-${q.quote_time.slice(6, 8)}`
    : chinaDateString()

  const out = [...bars]
  const last = out[out.length - 1]
  if (last && last.time.slice(0, 10) === today) {
    out[out.length - 1] = {
      ...last,
      close: q.now,
      high: Math.max(last.high, q.high || q.now),
      low: Math.min(last.low || q.now, q.now),
    }
  } else {
    out.push({
      time: today,
      open: q.open,
      high: Math.max(q.high || q.now, q.now),
      low: Math.min(q.low || q.now, q.now),
      close: q.now,
      volume: q.volume / 100,
    })
  }
  return out
})

const chartOption = computed<EChartsOption>(() => {
  if (tab.value === 'minute') {
    return buildMinuteOption(
      minutePoints.value,
      prevClose.value,
      quote.value?.now ?? 0,
      quote.value?.limit_up ?? 0,
      quote.value?.limit_down ?? 0,
    )
  }
  return buildKlineOption(
    fullBars.value,
    zoom.value,
    prevClose.value,
    quote.value?.now ?? 0,
    currentPeriod.value,
  )
})

const chartLoading = computed(() => {
  if (tab.value === 'minute') return !minuteLoaded.value && !liveError.value
  return klineLoading.value && !klineError.value && fullBars.value.length === 0
})

const chartErrorText = computed(() => {
  if (tab.value === 'minute') {
    return minutePoints.value.length ? '' : liveError.value
  }
  return fullBars.value.length ? '' : klineError.value
})

function refreshCurrent() {
  if (tab.value === 'minute') {
    void refreshLive()
    return
  }
  const key = currentKey.value
  const next = { ...klineCache.value }
  delete next[key]
  klineCache.value = next
  void loadKline(true)
}

function switchTab(next: TabKey) {
  if (next === tab.value) return
  tab.value = next
}

const eastmoneyUrl = computed(() => `https://quote.eastmoney.com/${fullCode}.html`)

function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape') ui.closeDetail()
}

onMounted(() => {
  window.addEventListener('keydown', onKeydown)
  document.body.style.overflow = 'hidden'
  quotes.setDemand(`detail:${fullCode}`, [fullCode])
  quotes.requestPoll()
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeydown)
  document.body.style.overflow = ''
  quotes.clearDemand(`detail:${fullCode}`)
})
</script>

<template>
  <Teleport to="body">
    <div class="detail-overlay" @mousedown.self="ui.closeDetail()">
      <div class="detail-dialog" :class="{ 'mobile-side-open': mobileSideOpen }">
        <!-- 头部 -->
        <header class="detail-head">
          <div class="identity">
            <div class="market-badge">{{ marketName }}</div>
            <div class="identity-main">
              <h2>
                {{ displayName }}
                <span class="code num">{{ fullCode }}</span>
                <span v-if="quote?.is_limit_up" class="tag tag-gold">涨停</span>
                <span v-else-if="quote?.is_limit_down" class="tag tag-down">跌停</span>
              </h2>
              <div class="quote-line">
                <span class="big-price num" :class="priceTone">
                  {{ quote ? fmtPrice(quote.now) : '—' }}
                </span>
                <span class="delta num" :class="priceTone">
                  {{ quote ? `${fmtSigned(quote.change)}  ${fmtPct(quote.change_percent)}` : '—' }}
                </span>
                <span class="muted updated">
                  <i class="live-dot" />
                  {{ fmtQuoteTime(quote?.quote_time || '') || '等待行情' }}
                </span>
              </div>
            </div>
          </div>

          <div class="head-stats">
            <div v-for="item in headStats" :key="item.label" class="kv">
              <span>{{ item.label }}</span>
              <b class="num" :class="item.cls">{{ item.value }}</b>
            </div>
          </div>

          <button class="icon-btn close-btn" title="关闭 (Esc)" @click="ui.closeDetail()">
            <AppIcon name="close" :size="17" />
          </button>
        </header>

        <!-- Tab -->
        <div class="tab-bar">
          <div class="tab-list">
            <button
              v-for="item in TABS"
              :key="item.key"
              class="tab-btn"
              :class="{ active: tab === item.key }"
              @click="switchTab(item.key)"
            >
              <AppIcon :name="item.icon" :size="15" />
              {{ item.label }}
            </button>
          </div>

          <div class="tab-tools">
            <div v-if="tab !== 'minute'" class="zoom-group">
              <button
                v-for="z in ZOOM_OPTIONS"
                :key="z"
                class="zoom-btn num"
                :class="{ active: zoom === z }"
                @click="zoom = z"
              >
                {{ z }}
              </button>
            </div>
            <button
              v-if="hasBook"
              class="btn btn-sm mobile-only"
              :class="{ 'btn-primary': mobileSideOpen }"
              @click="mobileSideOpen = !mobileSideOpen"
            >
              <AppIcon name="layers" :size="13" />
              {{ mobileSideOpen ? '收起盘口' : '盘口 · 成交' }}
            </button>
            <span class="muted refresh-hint">
              {{ tab === 'minute' ? '盘中 3 秒刷新分时与逐笔' : '滚轮缩放 · 拖动平移' }}
            </span>
            <button class="icon-btn" title="刷新当前图表" @click="refreshCurrent">
              <AppIcon name="refresh" :size="16" />
            </button>
            <a class="icon-btn" :href="eastmoneyUrl" target="_blank" rel="noopener" title="打开东方财富页面">
              <AppIcon name="external" :size="16" />
            </a>
          </div>
        </div>

        <!-- 图表 + 右侧盘口 -->
        <div class="detail-body">
          <div class="chart-panel">
            <BaseChart :option="chartOption" height="100%" />
            <div v-if="chartLoading" class="chart-overlay">
              <span class="spinner" style="width: 22px; height: 22px" />
              <span>加载中…</span>
            </div>
            <div v-else-if="chartErrorText" class="chart-overlay error">
              <AppIcon name="warning" :size="20" />
              <span>{{ chartErrorText }}</span>
            </div>
            <div v-if="tab === 'minute'" class="chart-hint">
              鼠标悬停查看分时明细 · 黄线为均价（VWAP）
            </div>
            <div v-else class="chart-hint">MA5 白 · MA10 金 · MA20 粉</div>
          </div>

          <aside v-if="hasBook" class="detail-side">
            <OrderBook :quote="quote" />
            <TradeTape :trades="trades" :prev-close="prevClose" />
          </aside>
        </div>

        <footer class="detail-foot">
          <span>数据源：腾讯分时 / 新浪·东财 K 线 / 东财逐笔</span>
          <span class="muted">
            现价与五档来自全局行情总线；盘中分时与逐笔每 3 秒刷新，休市自动降频
          </span>
        </footer>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.detail-overlay {
  position: fixed;
  inset: 0;
  z-index: 110;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  background: rgba(3, 6, 11, 0.72);
  backdrop-filter: blur(6px);
  animation: fadeIn 0.16s ease;
}
.detail-dialog {
  display: flex;
  flex-direction: column;
  width: min(1280px, 96vw);
  height: min(880px, 91vh);
  border-radius: 18px;
  border: 1px solid var(--border-strong);
  background: linear-gradient(180deg, #131b28, #0b111a);
  box-shadow: 0 30px 90px rgba(0, 0, 0, 0.6);
  overflow: hidden;
  animation: slideUp 0.2s ease;
}

.detail-head {
  display: flex;
  align-items: center;
  gap: 22px;
  padding: 14px 18px;
  border-bottom: 1px solid var(--border);
  background: radial-gradient(600px 120px at 0% 0%, rgba(86, 162, 255, 0.1), transparent 70%);
}
.identity {
  display: flex;
  align-items: center;
  gap: 12px;
  flex: 0 0 auto;
}
.market-badge {
  width: 38px;
  height: 38px;
  border-radius: 10px;
  display: grid;
  place-items: center;
  font-size: 11px;
  font-weight: 700;
  color: var(--blue);
  background: var(--blue-soft);
  border: 1px solid rgba(86, 162, 255, 0.24);
}
.identity-main h2 {
  margin: 0;
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 18px;
  letter-spacing: 0.3px;
}
.identity-main .code {
  font-size: 11px;
  color: var(--text-3);
  font-weight: 500;
}
.quote-line {
  display: flex;
  align-items: baseline;
  gap: 10px;
  margin-top: 2px;
}
.big-price {
  font-size: 23px;
  font-weight: 700;
  line-height: 1.1;
}
.delta {
  font-size: 12.5px;
  font-weight: 600;
}
.updated {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 10px;
}
.updated .live-dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--down);
  box-shadow: 0 0 7px var(--down);
}

.head-stats {
  flex: 1;
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 3px 18px;
  max-width: 620px;
}
.kv {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
  padding: 2px 0;
  border-bottom: 1px dashed rgba(132, 152, 184, 0.1);
}
.kv span {
  color: var(--text-3);
  font-size: 10.5px;
  white-space: nowrap;
}
.kv b {
  font-size: 12px;
  font-weight: 600;
}
.close-btn {
  margin-left: auto;
  flex: 0 0 auto;
}

.tab-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 8px 16px;
  border-bottom: 1px solid var(--border);
  background: rgba(255, 255, 255, 0.016);
}
.tab-list {
  display: flex;
  gap: 4px;
}
.tab-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 30px;
  padding: 0 13px;
  border-radius: 8px;
  border: 1px solid transparent;
  background: transparent;
  color: var(--text-3);
  font-size: 12.5px;
  font-weight: 600;
  white-space: nowrap;
  transition: all 0.15s ease;
}
.tab-btn:hover {
  color: var(--text-2);
  background: rgba(255, 255, 255, 0.04);
}
.tab-btn.active {
  color: var(--text);
  background: rgba(86, 162, 255, 0.14);
  border-color: rgba(86, 162, 255, 0.22);
}
.tab-tools {
  display: flex;
  align-items: center;
  gap: 8px;
}
.zoom-group {
  display: flex;
  border: 1px solid var(--border);
  border-radius: 8px;
  overflow: hidden;
}
.zoom-btn {
  height: 28px;
  padding: 0 9px;
  border: none;
  background: transparent;
  color: var(--text-3);
  font-size: 10.5px;
  border-right: 1px solid var(--border);
}
.zoom-btn:last-child {
  border-right: none;
}
.zoom-btn:hover {
  color: var(--text);
  background: rgba(255, 255, 255, 0.05);
}
.zoom-btn.active {
  color: var(--blue);
  background: var(--blue-soft);
}
.refresh-hint {
  font-size: 10px;
}

.detail-body {
  flex: 1;
  min-height: 0;
  display: flex;
  gap: 12px;
  padding: 10px 14px 12px;
}
.chart-panel {
  position: relative;
  flex: 1;
  min-width: 0;
  min-height: 0;
  border-radius: 12px;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.012), rgba(255, 255, 255, 0.004));
  border: 1px solid rgba(132, 152, 184, 0.07);
  overflow: hidden;
}
.chart-panel :deep(.base-chart) {
  height: 100% !important;
}
.chart-overlay {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  color: var(--text-3);
  font-size: 12.5px;
  background: rgba(9, 13, 20, 0.55);
  backdrop-filter: blur(2px);
}
.chart-overlay.error {
  color: var(--orange);
}
.chart-hint {
  position: absolute;
  right: 12px;
  top: 7px;
  color: var(--text-3);
  font-size: 9.5px;
  pointer-events: none;
  opacity: 0.8;
}
.detail-side {
  flex: 0 0 292px;
  display: flex;
  flex-direction: column;
  gap: 10px;
  min-height: 0;
}

.detail-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 7px 18px;
  border-top: 1px solid var(--border);
  font-size: 10px;
  color: var(--text-3);
  background: rgba(255, 255, 255, 0.015);
}

@keyframes fadeIn {
  from { opacity: 0; }
}
@keyframes slideUp {
  from { opacity: 0; transform: translateY(12px) scale(0.99); }
}

@media (max-width: 1024px) {
  .head-stats {
    grid-template-columns: repeat(5, minmax(0, 1fr));
    gap: 3px 10px;
  }
  .detail-side {
    flex-basis: 250px;
  }
}
@media (max-width: 860px) {
  .detail-overlay {
    padding: 0;
  }
  .detail-dialog {
    width: 100vw;
    height: 100vh;
    border-radius: 0;
  }
  .detail-head {
    flex-wrap: wrap;
    gap: 10px;
  }
  .identity-main h2,
  .quote-line {
    flex-wrap: wrap;
  }
  .head-stats {
    order: 3;
    flex-basis: 100%;
    max-width: none;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 2px 12px;
  }
  .kv span {
    font-size: 10px;
  }
  .kv b {
    font-size: 11px;
  }
  .close-btn {
    margin-left: auto;
  }
  .tab-bar {
    flex-wrap: wrap;
  }
  .tab-list {
    flex: 1 1 100%;
  }
  .tab-btn {
    flex: 1 0 auto;
    justify-content: center;
  }
  .tab-tools {
    flex: 1 1 100%;
    justify-content: flex-end;
  }
  .refresh-hint {
    display: none;
  }
  .chart-hint {
    display: none;
  }
  .detail-body {
    flex-direction: row;
  }
  .detail-side {
    display: none;
  }
  .detail-dialog.mobile-side-open .detail-body {
    flex-direction: column;
    gap: 8px;
    overflow-y: auto;
    overflow-x: hidden;
  }
  /* 手机展开时：上方 K 线，下方盘口与最近成交左右并排，一屏可见 */
  .detail-dialog.mobile-side-open .chart-panel {
    flex: 0 0 24vh;
    min-height: 180px;
  }
  .detail-dialog.mobile-side-open .detail-side {
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
    gap: 8px;
    width: 100%;
    flex: 0 0 auto;
    min-height: auto;
    max-height: none;
    overflow: visible;
    margin-top: 0;
  }
  .detail-dialog.mobile-side-open .orderbook,
  .detail-dialog.mobile-side-open .trades {
    min-width: 0;
    min-height: 0;
  }
  /* 半屏宽度下的紧凑盘口：隐藏手数列 */
  .detail-dialog.mobile-side-open .detail-side :deep(.ob-head) {
    padding: 8px;
    font-size: 11px;
  }
  .detail-dialog.mobile-side-open .detail-side :deep(.ob-meta) {
    font-size: 9.5px;
  }
  .detail-dialog.mobile-side-open .detail-side :deep(.levels) {
    padding: 3px 0;
  }
  .detail-dialog.mobile-side-open .detail-side :deep(.level-row) {
    grid-template-columns: 26px minmax(0, 1fr) 42px;
    gap: 2px;
    height: 21px;
    padding: 0 6px;
  }
  .detail-dialog.mobile-side-open .detail-side :deep(.level-volume) {
    display: none;
  }
  .detail-dialog.mobile-side-open .detail-side :deep(.side-label) {
    font-size: 9.5px;
  }
  .detail-dialog.mobile-side-open .detail-side :deep(.level-price) {
    font-size: 10.5px;
  }
  .detail-dialog.mobile-side-open .detail-side :deep(.level-amount) {
    font-size: 9.5px;
  }
  .detail-dialog.mobile-side-open .detail-side :deep(.ob-sep) {
    margin: 3px 6px;
    padding: 2px 0;
    font-size: 9.5px;
  }
  /* 半屏宽度下的紧凑成交 */
  .detail-dialog.mobile-side-open .detail-side :deep(.trades-head) {
    padding: 8px;
    font-size: 11px;
  }
  .detail-dialog.mobile-side-open .detail-side :deep(.trades-head .muted) {
    display: none;
  }
  .detail-dialog.mobile-side-open .detail-side :deep(.trade-list) {
    padding: 3px 4px 4px;
  }
  .detail-dialog.mobile-side-open .detail-side :deep(.trade-row) {
    grid-template-columns: 40px 12px minmax(0, 1fr) 42px;
    gap: 2px;
    height: 21px;
    padding: 0 4px;
  }
  .detail-dialog.mobile-side-open .detail-side :deep(.trade-time) {
    font-size: 9px;
  }
  .detail-dialog.mobile-side-open .detail-side :deep(.trade-side) {
    font-size: 9px;
  }
  .detail-dialog.mobile-side-open .detail-side :deep(.trade-price) {
    font-size: 10px;
  }
  .detail-dialog.mobile-side-open .detail-side :deep(.trade-amount) {
    font-size: 9px;
  }
}

@media (max-width: 380px) {
  .head-stats {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
