<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import EmotionPanel from '@/components/EmotionPanel.vue'
import IndustryHeat from '@/components/IndustryHeat.vue'
import LadderBoard from '@/components/LadderBoard.vue'
import AppIcon from '@/components/AppIcon.vue'
import { useLadderStore } from '@/stores/ladder'
import { useQuotesStore } from '@/stores/quotes'
import { useUiStore } from '@/stores/ui'
import type { LimitUpStock } from '@/api/types'
import type { LadderEvent, LadderLiveRow, TagTone } from '@/types/ui'
import { downloadCsv, fmtAmount, fmtClock, fmtDateTime, fmtPct } from '@/utils/format'

const router = useRouter()
const ladder = useLadderStore()
const quotes = useQuotesStore()
const ui = useUiStore()

const activeIndustry = ref('')
const events = ref<Record<string, LadderEvent>>({})
const eventsDate = ref('')
const prevLimit = new Map<string, boolean>()

onMounted(() => {
  void ladder.loadSnapshot(false)
})

watch(
  () => ladder.snapshot,
  (snap) => {
    const codes = snap ? [...snap.limit_up, ...snap.broken].map((s) => s.code) : []
    quotes.setDemand('ladder', codes)
    if (codes.length) quotes.requestPoll()
  },
  { immediate: true },
)
onBeforeUnmount(() => quotes.clearDemand('ladder'))

watch(
  () => ladder.snapshot?.qdate,
  (qdate) => {
    events.value = {}
    prevLimit.clear()
    eventsDate.value = qdate || ''
  },
)

watch(() => quotes.lastUpdated, updateEvents)

function updateEvents() {
  const snap = ladder.snapshot
  if (!snap) return
  if (eventsDate.value !== snap.qdate) {
    events.value = {}
    prevLimit.clear()
    eventsDate.value = snap.qdate
  }
  const hhmm = fmtClock(new Date()).slice(0, 5)
  for (const stock of snap.limit_up) {
    const quote = quotes.map[stock.code]
    if (!quote) continue
    const prev = prevLimit.get(stock.plain_code)
    const cur = quote.is_limit_up
    if (prev === true && !cur) {
      const ev = events.value[stock.plain_code] ?? { open_at: '', reseals: 0, opened: false }
      ev.open_at = hhmm
      ev.opened = true
      events.value = { ...events.value, [stock.plain_code]: ev }
    } else if (prev === false && cur) {
      const ev = events.value[stock.plain_code] ?? { open_at: '', reseals: 0, opened: false }
      ev.reseals = (ev.reseals || 0) + 1
      ev.opened = false
      events.value = { ...events.value, [stock.plain_code]: ev }
    }
    prevLimit.set(stock.plain_code, cur)
  }
}

function makeLive(stock: LimitUpStock): LadderLiveRow {
  const quote = quotes.map[stock.code]
  const opened = !stock.is_broken && !!quote && quote.limit_up > 0 && !quote.is_limit_up
  const seal = quote ? quote.seal_amount : null
  const ratio = seal && quote && quote.amount > 0 ? seal / quote.amount : 0

  let sealTone: TagTone | '' = ''
  if (quote) {
    if (seal === 0) sealTone = stock.is_broken ? 'muted' : 'orange'
    else if (stock.seal_fund > 0 && (seal ?? 0) < stock.seal_fund * 0.8) sealTone = 'orange'
    else sealTone = 'up'
  }

  const ev = events.value[stock.plain_code]
  let state = ''
  let stateTone: TagTone | '' = ''
  if (ev) {
    if (quote && !quote.is_limit_up) {
      state = `开${ev.open_at}`
      stateTone = 'orange'
    } else if (ev.reseals) {
      state = `回封${ev.reseals}`
      stateTone = 'gold'
    }
  }

  return {
    stock,
    price: quote?.now ?? stock.price,
    pct: quote?.change_percent ?? stock.change_pct,
    turnover: quote?.turnover_rate ?? stock.turnover,
    opened,
    seal,
    ratio,
    state,
    stateTone,
    sealTone,
  }
}

const snapshot = computed(() => ladder.snapshot)
const stats = computed(() => snapshot.value?.stats ?? null)
const industries = computed(() => snapshot.value?.industries ?? [])

const filteredLimitUp = computed(() => {
  const list = snapshot.value?.limit_up ?? []
  if (!activeIndustry.value) return list
  return list.filter((stock) => stock.industry === activeIndustry.value)
})

const filteredBroken = computed(() => {
  const list = snapshot.value?.broken ?? []
  if (!activeIndustry.value) return list
  return list.filter((stock) => stock.industry === activeIndustry.value)
})

const groups = computed(() => {
  const buckets = new Map<number, LadderLiveRow[]>()
  for (const stock of filteredLimitUp.value) {
    if (stock.boards < 2) continue
    const row = makeLive(stock)
    if (!buckets.has(stock.boards)) buckets.set(stock.boards, [])
    buckets.get(stock.boards)!.push(row)
  }
  return [...buckets.entries()]
    .sort((a, b) => b[0] - a[0])
    .map(([boards, rows]) => ({
      boards,
      rows: rows.sort((a, b) => a.stock.first_seal.localeCompare(b.stock.first_seal)),
    }))
})

const firstRows = computed(() =>
  filteredLimitUp.value
    .filter((stock) => stock.boards === 1)
    .map(makeLive)
    .sort((a, b) => a.stock.first_seal.localeCompare(b.stock.first_seal)),
)

const brokenRows = computed(() =>
  filteredBroken.value
    .map(makeLive)
    .sort(
      (a, b) =>
        b.stock.boards - a.stock.boards ||
        a.stock.first_seal.localeCompare(b.stock.first_seal),
    ),
)

const filteredCount = computed(
  () => groups.value.reduce((sum, g) => sum + g.rows.length, 0) + firstRows.value.length + brokenRows.value.length,
)

const heightDist = computed(() => {
  const snap = snapshot.value
  if (!snap) return []
  const buckets = new Map<number, number>()
  for (const stock of snap.limit_up) {
    if (stock.boards < 2) continue
    buckets.set(stock.boards, (buckets.get(stock.boards) ?? 0) + 1)
  }
  return [...buckets.entries()]
    .sort((a, b) => b[0] - a[0])
    .map(([boards, count]) => ({ boards, count }))
})
const maxHeightCount = computed(() => Math.max(1, ...heightDist.value.map((d) => d.count)))

const quoteUpdated = computed(() =>
  quotes.lastUpdated ? fmtDateTime(new Date(quotes.lastUpdated)) : '—',
)

function pickIndustry(industry: string) {
  activeIndustry.value = activeIndustry.value === industry ? '' : industry
}

async function refresh(force = false) {
  try {
    await ladder.loadSnapshot(force)
    if (ladder.error) ui.notify(ladder.error, 'warning')
    else ui.notify(force ? '梯队快照已重新拉取' : '梯队快照已刷新', 'success', 1500)
  } catch (e) {
    ui.notify(`刷新失败：${e instanceof Error ? e.message : e}`, 'error')
  }
}

function exportCsv() {
  const header = ['分组', '代码', '名称', '现价', '涨跌幅%', '板数', '首封', '实时封单', '封单快照', '封成比%', '换手%', '状态', '行业']
  const body: (string | number)[][] = []
  const push = (row: LadderLiveRow, group: string) => {
    body.push([
      group,
      row.stock.code,
      row.stock.name,
      row.price,
      row.pct,
      row.stock.board_label,
      row.stock.first_seal,
      row.seal ?? '',
      row.stock.seal_fund,
      row.ratio ? (row.ratio * 100).toFixed(2) : '',
      row.turnover,
      row.state,
      row.stock.industry,
    ])
  }
  for (const group of groups.value) for (const row of group.rows) push(row, `连板${group.boards}板`)
  for (const row of firstRows.value) push(row, '首板')
  for (const row of brokenRows.value) push(row, '炸板池')
  const stamp = new Date().toISOString().slice(0, 19).replace(/[-:T]/g, '')
  downloadCsv(`ladder_${snapshot.value?.qdate ?? 'unknown'}_${stamp}.csv`, [header, ...body])
  ui.notify('已导出连板梯队 CSV', 'success', 1800)
}
</script>

<template>
  <div class="ladder-view">
    <!-- 工具条 -->
    <section class="ladder-toolbar panel">
      <div class="row wrap grow">
        <h2 class="page-title">连板梯队</h2>
        <span v-if="snapshot" class="date-badge num">{{ snapshot.qdate_display }}</span>
        <span v-if="snapshot" class="pill tone-up">
          <i class="live-dot" />
          涨停 {{ snapshot.stats.up }} · 炸板 {{ snapshot.stats.broken }}
        </span>
        <span v-if="snapshot" class="muted small">
          快照 {{ snapshot.fetched_at }} · 行情 {{ quoteUpdated }}
        </span>
      </div>
      <div class="toolbar">
        <button class="btn btn-sm" :disabled="ladder.loading || ladder.loadingForce" @click="refresh(false)">
          <span v-if="ladder.loading" class="spinner" />
          <AppIcon v-else name="refresh" :size="14" />
          刷新
        </button>
        <button class="btn btn-sm" :disabled="ladder.loading || ladder.loadingForce" @click="refresh(true)">
          <AppIcon name="refresh" :size="14" />
          强制重拉
        </button>
        <button class="btn btn-sm" @click="router.push('/auction')">
          <AppIcon name="clock" :size="14" />
          竞价
        </button>
        <button class="btn btn-sm" @click="router.push('/history')">
          <AppIcon name="archive" :size="14" />
          历史
        </button>
        <button class="btn btn-sm" @click="exportCsv">
          <AppIcon name="download" :size="14" />
          导出
        </button>
      </div>
    </section>

    <!-- 加载 / 错误 -->
    <section v-if="!snapshot && (ladder.loading || ladder.loadingForce)" class="panel loading-panel">
      <div class="spinner" style="width: 24px; height: 24px" />
      <div>
        <strong>正在拉取涨停池…</strong>
        <div class="muted">首次打开需逐日回溯交易日，通常 1~5 秒</div>
      </div>
    </section>

    <section v-else-if="!snapshot && ladder.error" class="panel error-panel">
      <AppIcon name="warning" :size="22" />
      <div>
        <strong>{{ ladder.error }}</strong>
        <div class="muted">请检查网络后重试</div>
      </div>
      <button class="btn btn-primary" @click="refresh(true)">重新加载</button>
    </section>

    <template v-if="snapshot && stats">
      <!-- 情绪面板 -->
      <EmotionPanel
        :stats="stats"
        :emotion="ladder.emotion"
        :emotion-loading="ladder.emotionLoading"
        :filter="activeIndustry"
      />

      <div class="ladder-layout">
        <!-- 主区 -->
        <div class="ladder-main">
          <LadderBoard
            :groups="groups"
            :first="firstRows"
            :broken="brokenRows"
            :filter="activeIndustry"
            @open="(code, name) => ui.openDetail(code, name)"
          />
        </div>

        <!-- 侧栏 -->
        <aside class="ladder-aside">
          <IndustryHeat :industries="industries" :active="activeIndustry" @pick="pickIndustry" />

          <section class="panel height-panel">
            <div class="panel-head">
              <div class="panel-title">
                <i class="dot gold-dot" />
                连板高度分布
              </div>
              <span class="panel-sub">共 {{ stats.consecutive }} 连板</span>
            </div>
            <div class="panel-body">
              <div v-if="!heightDist.length" class="empty-state" style="padding: 22px 8px">
                今日暂无连板
              </div>
              <div v-else class="height-list">
                <div v-for="item in heightDist" :key="item.boards" class="height-row">
                  <span class="height-label num">{{ item.boards }}板</span>
                  <div class="height-bar">
                    <i :style="{ width: `${(item.count / maxHeightCount) * 100}%` }" />
                  </div>
                  <span class="height-count num">{{ item.count }}</span>
                </div>
              </div>
            </div>
          </section>

          <section class="panel legend-panel">
            <div class="panel-head">
              <div class="panel-title"><i class="dot" />图例与口径</div>
            </div>
            <div class="panel-body legend-body">
              <div class="legend-row"><span class="tag tag-gold">≥3板</span> 高位人气，重点观察晋级</div>
              <div class="legend-row"><span class="tag tag-orange">2板</span> 连板梯队中坚</div>
              <div class="legend-row"><span class="tag tag-blue">首板</span> 含「N天M板」统计</div>
              <div class="legend-row"><span class="tag tag-orange">开14:23</span> 涨停被打开，注意炸板风险</div>
              <div class="legend-row"><span class="tag tag-muted">炸板池</span> 触板未封住，不列入涨停家数</div>
              <div class="legend-row muted small">
                封单 = 腾讯实时买一价 × 买一量；封成比 = 封单 / 成交额。
                封单较快照缩水 20% 以上标橙。点击行查看个股详情。
              </div>
              <div class="legend-row muted small">
                过滤后 {{ filteredCount }} 只 · 晋级率分母是昨日涨停总数。
              </div>
            </div>
          </section>
        </aside>
      </div>
    </template>
  </div>
</template>

<style scoped>
.ladder-view {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.ladder-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding: 13px 18px;
  flex-wrap: wrap;
}
.page-title {
  margin: 0;
  font-size: 18px;
  letter-spacing: 0.3px;
}
.date-badge {
  padding: 3px 9px;
  border-radius: 6px;
  border: 1px solid var(--border);
  background: rgba(255, 255, 255, 0.035);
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
.error-panel .btn {
  margin-left: auto;
}
.ladder-layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 340px;
  gap: 16px;
  align-items: start;
}
.ladder-main {
  min-width: 0;
}
.ladder-aside {
  display: flex;
  flex-direction: column;
  gap: 16px;
  position: sticky;
  top: 86px;
}
.gold-dot {
  background: var(--gold) !important;
  box-shadow: 0 0 10px var(--gold) !important;
}
.height-list {
  display: flex;
  flex-direction: column;
  gap: 9px;
}
.height-row {
  display: flex;
  align-items: center;
  gap: 9px;
}
.height-label {
  flex: 0 0 34px;
  font-size: 11.5px;
  color: var(--gold);
  font-weight: 700;
}
.height-bar {
  flex: 1;
  height: 9px;
  border-radius: 99px;
  background: rgba(255, 255, 255, 0.05);
  overflow: hidden;
}
.height-bar i {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, rgba(244, 201, 107, 0.35), var(--gold));
  transition: width 0.45s ease;
}
.height-count {
  flex: 0 0 24px;
  text-align: right;
  font-size: 11.5px;
  color: var(--text-2);
}
.legend-body {
  display: flex;
  flex-direction: column;
  gap: 9px;
  padding-top: 12px;
}
.legend-row {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 11.5px;
  color: var(--text-2);
  line-height: 1.5;
}
.legend-row.small {
  font-size: 10.5px;
  color: var(--text-3);
  display: block;
}

@media (max-width: 1240px) {
  .ladder-layout {
    grid-template-columns: minmax(0, 1fr);
  }
  .ladder-aside {
    position: static;
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
@media (max-width: 760px) {
  .ladder-aside {
    grid-template-columns: 1fr;
  }
  .ladder-toolbar {
    align-items: flex-start;
  }
}
</style>
