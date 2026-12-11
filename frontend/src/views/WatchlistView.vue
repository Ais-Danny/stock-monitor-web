<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import QuoteTable from '@/components/QuoteTable.vue'
import WatchMobileList from '@/components/WatchMobileList.vue'
import StatTile from '@/components/StatTile.vue'
import AppIcon from '@/components/AppIcon.vue'
import ImportWatchlistDialog from '@/components/ImportWatchlistDialog.vue'
import { usePolling } from '@/composables/usePolling'
import { useMediaQuery } from '@/composables/useMediaQuery'
import { useConfigStore } from '@/stores/config'
import { useLadderStore } from '@/stores/ladder'
import { useQuotesStore } from '@/stores/quotes'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import type { RowTag, WatchRow, WatchSortKey } from '@/types/ui'
import { downloadCsv, fmtAmount, fmtDateTime, fmtPct, tone } from '@/utils/format'

const config = useConfigStore()
const quotes = useQuotesStore()
const ladder = useLadderStore()
const ui = useUiStore()

const manage = ref(false)
const sortKey = ref<WatchSortKey>('default')
const sortDir = ref<'asc' | 'desc'>('desc')
const isMobile = useMediaQuery('(max-width: 720px)')
const showImport = ref(false)

function onImported() {
  quotes.requestPoll(true)
}

const INDEX_CODES = new Set(['sh000001', 'sz399001', 'sz399006', 'sh000688'])
const auth = useAuthStore()
const sortStorageKey = computed(
  () => `stock-monitor:watch-sort:${auth.user?.id ?? 'anon'}`,
)

function loadSortPref() {
  try {
    let raw = localStorage.getItem(sortStorageKey.value)
    if (!raw) {
      const legacy = localStorage.getItem('stock-monitor:watch-sort')
      if (legacy) {
        raw = legacy
        localStorage.setItem(sortStorageKey.value, legacy)
        localStorage.removeItem('stock-monitor:watch-sort')
      }
    }
    if (!raw) return
    const parsed = JSON.parse(raw)
    if (parsed?.key) sortKey.value = parsed.key
    if (parsed?.dir === 'asc' || parsed?.dir === 'desc') sortDir.value = parsed.dir
  } catch {
    // ignore
  }
}
loadSortPref()

watch(sortStorageKey, () => loadSortPref())

watch([sortKey, sortDir], () => {
  localStorage.setItem(
    sortStorageKey.value,
    JSON.stringify({ key: sortKey.value, dir: sortDir.value }),
  )
})

onMounted(() => {
  void ladder.loadSnapshot(false).catch(() => undefined)
})
usePolling(
  async () => {
    if (!config.loaded) return
    await ladder.loadSnapshot(false)
  },
  () => 5 * 60 * 1000,
)

watch(
  () => config.stockList,
  (codes) => quotes.setDemand('watchlist', codes),
  { immediate: true },
)
onBeforeUnmount(() => quotes.clearDemand('watchlist'))

const ztMap = computed<Record<string, RowTag>>(() => {
  const map: Record<string, RowTag> = {}
  const snapshot = ladder.snapshot
  if (!snapshot) return map
  for (const stock of snapshot.broken) {
    map[stock.code] = { text: '炸', tone: 'muted' }
  }
  for (const stock of snapshot.limit_up) {
    const toneByBoard: RowTag['tone'] =
      stock.boards >= 3 ? 'gold' : stock.boards === 2 ? 'orange' : 'blue'
    map[stock.code] = { text: stock.board_label, tone: toneByBoard }
  }
  return map
})

const rows = computed<WatchRow[]>(() =>
  config.stockList.map((code) => {
    const quote = quotes.map[code] ?? null
    return {
      prefixed: code,
      code: code.slice(2),
      name: quote?.name || code.slice(2),
      quote,
      tag: ztMap.value[code],
    }
  }),
)

function sortValue(row: WatchRow): number {
  const q = row.quote
  if (!q) return sortKey.value === 'dist' ? 9999 : -Infinity
  switch (sortKey.value) {
    case 'price':
      return q.now
    case 'pct':
      return q.change_percent
    case 'change':
      return q.change
    case 'turnover':
      return q.turnover_rate
    case 'volr':
      return q.volume_ratio
    case 'dist':
      if (q.limit_up <= 0) return 9999
      return q.is_limit_up ? 0 : q.pct_to_limit_up
    case 'amount':
      return q.amount
    default:
      return 0
  }
}

const sortedRows = computed(() => {
  const list = [...rows.value]
  if (sortKey.value === 'default') return list
  list.sort((a, b) => {
    const diff = sortValue(a) - sortValue(b)
    return sortDir.value === 'asc' ? diff : -diff
  })
  return list
})

/** 指数成交额是全市场口径，汇总统计时排除，避免污染自选个股的平均涨幅/成交额 */
const stockRows = computed(() =>
  rows.value.filter((row) => !INDEX_CODES.has(row.prefixed)),
)
const indexCount = computed(() => rows.value.length - stockRows.value.length)

function onSort(key: WatchSortKey) {
  if (manage.value) manage.value = false
  if (sortKey.value === key) {
    sortDir.value = sortDir.value === 'asc' ? 'desc' : 'asc'
  } else {
    sortKey.value = key
    sortDir.value = key === 'dist' ? 'asc' : 'desc'
  }
}

function resetSort() {
  sortKey.value = 'default'
}

function onMobileSort(event: Event) {
  const key = (event.target as HTMLSelectElement).value as WatchSortKey
  sortKey.value = key
  sortDir.value = key === 'dist' ? 'asc' : 'desc'
  if (manage.value) manage.value = false
}

function onReorderBlocked() {
  ui.notify('请先切换为「默认顺序」，再长按拖动排序', 'warning', 2400)
}

function toggleManage() {
  manage.value = !manage.value
  if (manage.value) {
    resetSort()
    ui.notify('拖动行或使用 ↑↓ 按钮调整顺序，调整后自动保存', 'info', 2600)
  }
}

async function onReorder(codes: string[]) {
  try {
    await config.reorder(codes)
    ui.notify('自选顺序已保存', 'success', 1600)
  } catch (e) {
    ui.notify(`保存失败：${e instanceof Error ? e.message : e}`, 'error')
  }
}

async function onRemove(code: string) {
  const row = rows.value.find((r) => r.prefixed === code)
  const name = row?.name || code
  if (!window.confirm(`从自选删除 ${name} (${code.slice(2)})？`)) return
  try {
    await config.remove(code)
    ui.notify(`已删除 ${name}`, 'success', 1600)
  } catch (e) {
    ui.notify(`删除失败：${e instanceof Error ? e.message : e}`, 'error')
  }
}

const stats = computed(() => {
  let up = 0
  let down = 0
  let flat = 0
  let limitUp = 0
  let limitDown = 0
  let nearLimit = 0
  let pctSum = 0
  let amount = 0
  let quoted = 0
  for (const row of stockRows.value) {
    const q = row.quote
    if (!q) continue
    quoted += 1
    amount += q.amount
    pctSum += q.change_percent
    if (q.is_limit_up) limitUp += 1
    else if (q.is_limit_down) limitDown += 1
    if (q.change_percent > 0) up += 1
    else if (q.change_percent < 0) down += 1
    else flat += 1
    if (!q.is_limit_up && q.limit_up > 0 && q.pct_to_limit_up > 0 && q.pct_to_limit_up < 3) {
      nearLimit += 1
    }
  }
  return {
    up,
    down,
    flat,
    limitUp,
    limitDown,
    nearLimit,
    quoted,
    avgPct: quoted ? pctSum / quoted : 0,
    amount,
  }
})

const breadth = computed(() => {
  const total = Math.max(1, stats.value.up + stats.value.down + stats.value.flat)
  return {
    up: (stats.value.up / total) * 100,
    flat: (stats.value.flat / total) * 100,
    down: (stats.value.down / total) * 100,
  }
})

const updatedText = computed(() =>
  quotes.lastUpdated ? fmtDateTime(new Date(quotes.lastUpdated)) : '—',
)

function exportCsv() {
  const header = ['代码', '名称', '最新价', '涨跌幅%', '涨跌额', '换手率%', '量比', '距涨停%', '成交额', '梯队']
  const body = sortedRows.value.map((row) => {
    const q = row.quote
    return [
      row.prefixed,
      row.name,
      q?.now ?? '',
      q?.change_percent ?? '',
      q?.change ?? '',
      q?.turnover_rate ?? '',
      q?.volume_ratio ?? '',
      q ? (q.is_limit_up ? '封板' : q.limit_up > 0 ? q.pct_to_limit_up.toFixed(2) : '') : '',
      q?.amount ?? '',
      row.tag?.text ?? '',
    ]
  })
  const stamp = new Date().toISOString().slice(0, 19).replace(/[-:T]/g, '')
  downloadCsv(`watchlist_${stamp}.csv`, [header, ...body])
  ui.notify('已导出自选行情 CSV', 'success', 1800)
}
</script>

<template>
  <div class="watchlist-view">
    <!-- 自选概况 -->
    <section class="hero panel">
      <div class="hero-left">
        <div class="eyebrow">WATCHLIST · 自选观察</div>
        <h2>
          自选池
          <span class="count">{{ config.stockList.length }}</span>
          <span class="count-label">只</span>
          <span v-if="indexCount" class="hero-note">其中指数 {{ indexCount }} 只</span>
        </h2>
        <div class="breadth">
          <div class="breadth-bar">
            <i class="b-up" :style="{ width: `${breadth.up}%` }" />
            <i class="b-flat" :style="{ width: `${breadth.flat}%` }" />
            <i class="b-down" :style="{ width: `${breadth.down}%` }" />
          </div>
          <div class="breadth-legend">
            <span class="up">上涨 {{ stats.up }}</span>
            <span class="muted">平盘 {{ stats.flat }}</span>
            <span class="down">下跌 {{ stats.down }}</span>
            <span class="muted">· 更新 {{ updatedText }}</span>
          </div>
        </div>
      </div>

      <div class="hero-stats">
        <StatTile label="平均涨幅" :value="fmtPct(stats.avgPct)" :tone="tone(stats.avgPct)" size="lg">
          <template #icon><AppIcon name="activity" :size="16" /></template>
          {{ stats.quoted }} / {{ stockRows.length }} 只个股有行情
        </StatTile>
        <StatTile label="涨停 / 跌停" :value="`${stats.limitUp} / ${stats.limitDown}`" tone="gold" size="lg">
          <template #icon><AppIcon name="fire" :size="16" /></template>
          距涨停 3% 内 {{ stats.nearLimit }} 只
        </StatTile>
        <StatTile label="成交额合计" :value="fmtAmount(stats.amount)" tone="blue" size="lg">
          <template #icon><AppIcon name="chart" :size="16" /></template>
          自选个股当日累计成交（不含指数）
        </StatTile>
      </div>
    </section>

    <!-- 自选表 -->
    <section class="panel table-panel">
      <div class="panel-head">
        <div class="panel-title">
          <i class="dot" />
          实时行情
          <span class="panel-sub">
            {{
              isMobile
                ? '点击打开详情 · 长按拖动排序 · 左右滑动删除'
                : '点击行打开详情 · 点击表头排序'
            }}
          </span>
        </div>
        <div class="toolbar">
          <select
            class="field mobile-sort"
            :value="sortKey"
            title="排序方式"
            @change="onMobileSort"
          >
            <option value="default">默认顺序</option>
            <option value="pct">涨幅↓</option>
            <option value="volr">量比↓</option>
            <option value="dist">距涨停↑</option>
            <option value="amount">成交额↓</option>
          </select>
          <button class="btn btn-sm desktop-only" :class="manage ? 'btn-primary' : ''" @click="toggleManage">
            <AppIcon name="drag" :size="14" />
            {{ manage ? '完成排序' : '管理顺序' }}
          </button>
          <button v-if="sortKey !== 'default'" class="btn btn-sm" @click="resetSort">
            恢复默认顺序
          </button>
          <button class="btn btn-sm" @click="ui.openSearch()">
            <AppIcon name="plus" :size="14" />
            添加自选
          </button>
          <button class="btn btn-sm" @click="showImport = true">
            <AppIcon name="upload" :size="14" />
            导入
          </button>
          <button class="btn btn-sm" @click="exportCsv">
            <AppIcon name="download" :size="14" />
            <span class="desktop-only">导出</span>
          </button>
          <button class="icon-btn desktop-only" title="立即刷新" @click="ui.requestRefresh()">
            <AppIcon name="refresh" :size="16" :class="{ spin: quotes.polling }" />
          </button>
        </div>
      </div>

      <div v-if="!config.loaded" class="loading-block">
        <div class="skeleton" style="height: 42px" />
        <div v-for="i in 6" :key="i" class="skeleton" style="height: 38px; margin-top: 8px" />
      </div>

      <template v-else>
        <WatchMobileList
          v-if="isMobile"
          :rows="sortedRows"
          :reorder-enabled="sortKey === 'default'"
          @open="(code, name) => ui.openDetail(code, name)"
          @remove="onRemove"
          @reorder="onReorder"
          @reorder-blocked="onReorderBlocked"
        />

        <QuoteTable
          v-else
          :rows="sortedRows"
          :manage="manage"
          :sort-key="sortKey"
          :sort-dir="sortDir"
          @open="(code, name) => ui.openDetail(code, name)"
          @remove="onRemove"
          @sort="onSort"
          @reorder="onReorder"
        />
      </template>
    </section>

    <ImportWatchlistDialog
      v-if="showImport"
      @close="showImport = false"
      @imported="onImported"
    />
  </div>
</template>

<style scoped>
.watchlist-view {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.hero {
  display: flex;
  align-items: stretch;
  gap: 24px;
  padding: 20px 22px;
  background:
    radial-gradient(700px 220px at 0% 0%, rgba(86, 162, 255, 0.12), transparent 65%),
    linear-gradient(180deg, rgba(24, 32, 46, 0.8), rgba(14, 19, 29, 0.9));
}
.hero-left {
  flex: 0 0 300px;
  display: flex;
  flex-direction: column;
  justify-content: center;
}
.eyebrow {
  color: var(--blue);
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 2.2px;
}
.hero h2 {
  margin: 8px 0 16px;
  font-size: 27px;
  letter-spacing: 0.4px;
}
.count {
  margin-left: 8px;
  font-family: var(--mono);
  color: var(--gold);
  font-size: 34px;
}
.count-label {
  margin-left: 4px;
  color: var(--text-3);
  font-size: 12px;
  font-weight: 600;
}
.hero-note {
  margin-left: 12px;
  color: var(--text-3);
  font-size: 11px;
  font-weight: 500;
  letter-spacing: 0;
}
.breadth-bar {
  display: flex;
  height: 8px;
  border-radius: 99px;
  overflow: hidden;
  background: rgba(255, 255, 255, 0.05);
}
.breadth-bar i {
  display: block;
  height: 100%;
  transition: width 0.45s ease;
}
.b-up { background: linear-gradient(90deg, #b83240, var(--up)); }
.b-flat { background: #3a4658; }
.b-down { background: linear-gradient(90deg, var(--down), #0e8a5e); }
.breadth-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin-top: 9px;
  font-size: 11.5px;
  font-weight: 600;
}

.hero-stats {
  flex: 1;
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  align-items: stretch;
}

.table-panel {
  min-height: 420px;
}
.loading-block {
  padding: 16px;
}

.spin {
  animation: spin 0.9s linear infinite;
}

@media (max-width: 1200px) {
  .hero {
    flex-direction: column;
    gap: 16px;
  }
  .hero-left {
    flex: auto;
  }
  .hero-stats {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}
@media (max-width: 720px) {
  .hero {
    padding: 14px;
    gap: 12px;
  }
  .hero-stats {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 8px;
  }
  .hero-stats > :last-child {
    grid-column: 1 / -1;
  }
  .hero h2 {
    font-size: 22px;
  }
  .count {
    font-size: 28px;
  }
}

.mobile-sort {
  display: none;
}

@media (max-width: 720px) {
  .mobile-sort {
    display: block;
    width: 112px;
    height: 30px;
    padding-left: 9px;
    font-size: 11.5px;
  }
}
</style>
