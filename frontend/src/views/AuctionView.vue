<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import AppIcon from '@/components/AppIcon.vue'
import StatTile from '@/components/StatTile.vue'
import MiniGauge from '@/components/MiniGauge.vue'
import { useLadderStore } from '@/stores/ladder'
import { useQuotesStore } from '@/stores/quotes'
import { useUiStore } from '@/stores/ui'
import type { LimitUpStock, Quote } from '@/api/types'
import {
  fmtAmount,
  fmtClock,
  fmtPct,
  fmtPrice,
  tone,
} from '@/utils/format'

interface AuctionRow {
  stock: LimitUpStock
  quote: Quote | null
}

const ladder = useLadderStore()
const quotes = useQuotesStore()
const ui = useUiStore()

const loading = ref(true)
const error = ref('')

onMounted(async () => {
  try {
    if (!ladder.historyDates.length) await ladder.loadHistoryDates()
    const latest = ladder.historyDates[0]
    if (latest) {
      await ladder.loadPrevious(latest)
    } else {
      await ladder.loadSnapshot(false)
      if (ladder.snapshot) await ladder.loadPrevious(ladder.snapshot.qdate)
    }
    if (!ladder.prevSnapshot) error.value = '未找到昨日涨停快照，请先在连板梯队页加载一次'
  } catch (e) {
    error.value = e instanceof Error ? e.message : '加载失败'
  } finally {
    loading.value = false
  }
})

const prev = computed(() => ladder.prevSnapshot)

watch(
  () => prev.value,
  (snap) => {
    const codes = snap ? snap.limit_up.map((s) => s.code) : []
    quotes.setDemand('auction', codes)
    if (codes.length) quotes.requestPoll()
  },
  { immediate: true },
)
onBeforeUnmount(() => quotes.clearDemand('auction'))

const rows = computed<AuctionRow[]>(() => {
  const list = (prev.value?.limit_up ?? []).map((stock) => ({
    stock,
    quote: quotes.map[stock.code] ?? null,
  }))
  return list.sort((a, b) => (b.quote?.change_percent ?? -999) - (a.quote?.change_percent ?? -999))
})

const stats = computed(() => {
  let red = 0
  let green = 0
  let surge = 0
  let crash = 0
  let sum = 0
  let valid = 0
  for (const row of rows.value) {
    const q = row.quote
    if (!q) continue
    valid += 1
    sum += q.change_percent
    if (q.change_percent > 0) red += 1
    else if (q.change_percent < 0) green += 1
    if (q.change_percent >= 3) surge += 1
    if (q.change_percent <= -3) crash += 1
  }
  return {
    red,
    green,
    surge,
    crash,
    valid,
    avg: valid ? sum / valid : 0,
    total: rows.value.length,
    redRate: red + green > 0 ? (red / (red + green)) * 100 : null,
  }
})

const buckets = computed(() => {
  const defs = [
    { label: '≤-5', test: (v: number) => v <= -5, tone: 'down' },
    { label: '-5~-3', test: (v: number) => v > -5 && v <= -3, tone: 'down' },
    { label: '-3~0', test: (v: number) => v > -3 && v < 0, tone: 'down' },
    { label: '0~3', test: (v: number) => v >= 0 && v < 3, tone: 'up' },
    { label: '3~5', test: (v: number) => v >= 3 && v < 5, tone: 'up' },
    { label: '≥5', test: (v: number) => v >= 5, tone: 'up' },
  ]
  const counts = defs.map((def) => ({
    ...def,
    count: rows.value.filter((row) => row.quote && def.test(row.quote.change_percent)).length,
  }))
  const max = Math.max(1, ...counts.map((item) => item.count))
  return counts.map((item) => ({ ...item, height: (item.count / max) * 100 }))
})

function stateTag(row: AuctionRow): { text: string; tone: string } {
  const q = row.quote
  if (!q) return { text: '', tone: '' }
  if (q.change_percent >= 3) return { text: '抢筹', tone: 'up' }
  if (q.change_percent <= -3) return { text: '核按钮', tone: 'down' }
  return { text: '', tone: '' }
}

function priceTone(row: AuctionRow): string {
  return row.quote ? tone(row.quote.change_percent) : 'flat'
}

async function refresh() {
  const latest = ladder.historyDates[0] || ladder.snapshot?.qdate
  if (latest) await ladder.loadPrevious(latest)
  quotes.requestPoll(true)
  ui.notify('竞价数据已刷新', 'success', 1500)
}

const updatedText = computed(() =>
  quotes.lastUpdated ? fmtClock(new Date(quotes.lastUpdated)) : '—',
)
</script>

<template>
  <div class="auction-view">
    <section class="panel head-panel">
      <div class="row wrap grow">
        <h2 class="page-title">昨日涨停 · 今日表现</h2>
        <span v-if="prev" class="date-badge num">{{ prev.qdate_display }} 涨停池</span>
        <span class="pill tone-up"><i class="live-dot" />行情 {{ updatedText }}</span>
        <span class="muted small">竞价高开是抢筹，低开是核按钮</span>
      </div>
      <button class="btn btn-sm" @click="refresh">
        <AppIcon name="refresh" :size="14" />
        刷新
      </button>
    </section>

    <section v-if="loading" class="panel loading-panel">
      <span class="spinner" style="width: 22px; height: 22px" />
      <div>
        <strong>正在加载昨日涨停池…</strong>
        <div class="muted">优先读取本地缓存，缺失时逐日回溯</div>
      </div>
    </section>

    <section v-else-if="error" class="panel error-panel">
      <AppIcon name="warning" :size="20" />
      <span>{{ error }}</span>
      <button class="btn btn-sm" @click="refresh">重试</button>
    </section>

    <template v-else>
      <div class="grid-stats">
        <StatTile label="红盘 / 绿盘" :value="`${stats.red} / ${stats.green}`" tone="up">
          <template #icon><AppIcon name="activity" :size="15" /></template>
          <template #value>
            <span class="up">{{ stats.red }}</span>
            <span class="slash">/</span>
            <span class="down">{{ stats.green }}</span>
          </template>
          共 {{ stats.total }} 只昨日涨停
        </StatTile>
        <StatTile label="抢筹 ≥3%" :value="stats.surge" unit="只" tone="gold">
          <template #icon><AppIcon name="fire" :size="15" /></template>
          高开抢筹，情绪强
        </StatTile>
        <StatTile label="核按钮 ≤-3%" :value="stats.crash" unit="只" tone="down">
          <template #icon><AppIcon name="warning" :size="15" /></template>
          低开核按钮，注意风险
        </StatTile>
        <StatTile label="平均涨幅" :value="fmtPct(stats.avg)" :tone="tone(stats.avg)">
          <template #icon><AppIcon name="chart" :size="15" /></template>
          仅统计已有行情的 {{ stats.valid }} 只
        </StatTile>
      </div>

      <div class="auction-layout">
        <section class="panel table-panel">
          <div class="panel-head">
            <div class="panel-title">
              <i class="dot" />
              竞价表现
              <span class="panel-sub">按今日涨幅降序 · 点击行查看详情</span>
            </div>
          </div>
          <div class="table-wrap tall">
            <table class="data-table auction-table">
              <thead>
                <tr>
                  <th class="left">代码</th>
                  <th class="left">名称</th>
                  <th>昨板</th>
                  <th>现价</th>
                  <th>今开</th>
                  <th>涨幅</th>
                  <th>量比</th>
                  <th>成交额</th>
                  <th class="left">状态</th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="row in rows"
                  :key="row.stock.code"
                  class="clickable"
                  @click="ui.openDetail(row.stock.code, row.stock.name)"
                >
                  <td class="left"><span class="code num">{{ row.stock.plain_code }}</span></td>
                  <td class="left"><span class="name">{{ row.stock.name }}</span></td>
                  <td>
                    <span class="tag" :class="row.stock.boards >= 2 ? 'tag-gold' : 'tag-blue'">
                      {{ row.stock.board_label }}
                    </span>
                  </td>
                  <td class="num" :class="priceTone(row)">
                    {{ row.quote ? fmtPrice(row.quote.now) : '—' }}
                  </td>
                  <td class="num" :class="row.quote ? (row.quote.open >= row.quote.prev_close ? 'up' : 'down') : 'flat'">
                    {{ row.quote ? fmtPrice(row.quote.open) : '—' }}
                  </td>
                  <td>
                    <span class="pct num bold" :class="priceTone(row)">
                      {{ row.quote ? fmtPct(row.quote.change_percent) : '—' }}
                    </span>
                  </td>
                  <td class="num" :class="row.quote && row.quote.volume_ratio >= 2 ? 'orange' : 'dim'">
                    {{ row.quote ? row.quote.volume_ratio.toFixed(2) : '—' }}
                  </td>
                  <td class="num dim">{{ row.quote ? fmtAmount(row.quote.amount) : '—' }}</td>
                  <td class="left">
                    <span v-if="stateTag(row).text" class="tag" :class="`tag-${stateTag(row).tone}`">
                      {{ stateTag(row).text }}
                    </span>
                    <span v-else class="muted">—</span>
                  </td>
                </tr>
              </tbody>
            </table>
            <div v-if="!rows.length" class="empty-state">
              <div class="empty-icon">⏰</div>
              <div>昨日涨停池为空</div>
            </div>
          </div>
        </section>

        <aside class="auction-aside">
          <section class="panel dist-panel">
            <div class="panel-head">
              <div class="panel-title"><i class="dot" />涨幅分布</div>
              <span class="panel-sub">今日竞价 / 表现</span>
            </div>
            <div class="panel-body">
              <div class="dist-chart">
                <div v-for="bucket in buckets" :key="bucket.label" class="dist-col">
                  <span class="dist-count num" :class="bucket.tone">{{ bucket.count }}</span>
                  <div class="dist-bar-track">
                    <i
                      class="dist-bar"
                      :class="bucket.tone"
                      :style="{ height: `${Math.max(3, bucket.height)}%` }"
                    />
                  </div>
                  <span class="dist-label">{{ bucket.label }}</span>
                </div>
              </div>
              <div class="dist-foot muted">单位：% · 柱高为该区间家数</div>
            </div>
          </section>

          <section class="panel gauge-panel">
            <div class="panel-head">
              <div class="panel-title"><i class="dot" />竞价温度</div>
            </div>
            <div class="gauge-body">
              <MiniGauge
                :value="stats.redRate"
                label="红盘率"
                tone="up"
                :size="104"
                hint="红盘数 / (红盘+绿盘)"
              />
              <div class="gauge-notes">
                <div class="note-row"><span class="up">抢筹</span> 涨幅 ≥ 3%，资金愿意高位接力</div>
                <div class="note-row"><span class="down">核按钮</span> 涨幅 ≤ -3%，隔夜资金集中出逃</div>
                <div class="note-row muted">09:15 - 09:25 竞价阶段参考价值最高</div>
              </div>
            </div>
          </section>
        </aside>
      </div>
    </template>
  </div>
</template>

<style scoped>
.auction-view {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.head-panel {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 13px 18px;
  flex-wrap: wrap;
}
.page-title {
  margin: 0;
  font-size: 18px;
}
.date-badge {
  padding: 3px 9px;
  border-radius: 6px;
  border: 1px solid var(--border);
  color: var(--text-2);
  font-size: 11.5px;
}
.small {
  font-size: 11px;
}
.loading-panel,
.error-panel {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 26px 22px;
}
.error-panel {
  color: var(--orange);
}
.auction-layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 356px;
  gap: 16px;
  align-items: start;
}
.auction-aside {
  display: flex;
  flex-direction: column;
  gap: 16px;
  position: sticky;
  top: 86px;
}
.auction-table {
  min-width: 820px;
}
.code {
  color: var(--text-3);
  font-size: 11.5px;
}
.name {
  font-weight: 600;
}
.pct {
  font-size: 12.5px;
}
.dist-chart {
  display: flex;
  align-items: flex-end;
  gap: 7px;
  height: 150px;
  padding-top: 6px;
}
.dist-col {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  height: 100%;
  gap: 4px;
}
.dist-count {
  font-size: 10.5px;
  font-weight: 700;
}
.dist-bar-track {
  flex: 1;
  width: 100%;
  display: flex;
  align-items: flex-end;
}
.dist-bar {
  display: block;
  width: 100%;
  border-radius: 4px 4px 0 0;
  transition: height 0.4s ease;
  min-height: 3px;
}
.dist-bar.up {
  background: linear-gradient(180deg, var(--up), rgba(255, 77, 94, 0.22));
}
.dist-bar.down {
  background: linear-gradient(180deg, var(--down), rgba(24, 201, 138, 0.2));
}
.dist-label {
  font-size: 9px;
  color: var(--text-3);
  font-family: var(--mono);
  white-space: nowrap;
}
.dist-foot {
  margin-top: 8px;
  font-size: 10px;
}
.gauge-body {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 16px;
}
.gauge-notes {
  display: flex;
  flex-direction: column;
  gap: 8px;
  font-size: 10.5px;
  color: var(--text-2);
  line-height: 1.55;
}
.note-row span {
  font-weight: 700;
}
.slash {
  margin: 0 4px;
  color: var(--text-3);
  font-weight: 400;
}

@media (max-width: 1180px) {
  .auction-layout {
    grid-template-columns: 1fr;
  }
  .auction-aside {
    position: static;
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
@media (max-width: 760px) {
  .auction-aside {
    grid-template-columns: 1fr;
  }
}
</style>
