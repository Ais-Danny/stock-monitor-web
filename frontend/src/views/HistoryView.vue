<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import * as api from '@/api/client'
import EmotionPanel from '@/components/EmotionPanel.vue'
import LadderBoard from '@/components/LadderBoard.vue'
import AppIcon from '@/components/AppIcon.vue'
import { useLadderStore } from '@/stores/ladder'
import { useUiStore } from '@/stores/ui'
import type { Emotion, LimitUpStock, ZtSnapshot } from '@/api/types'
import type { LadderLiveRow } from '@/types/ui'

const router = useRouter()
const route = useRoute()
const ladder = useLadderStore()
const ui = useUiStore()

const selected = ref('')
const snapshot = ref<ZtSnapshot | null>(null)
const emotion = ref<Emotion | null>(null)
const loading = ref(false)
const error = ref('')
const activeIndustry = ref('')

onMounted(async () => {
  try {
    await ladder.loadHistoryDates()
    void ladder.loadTrend()
    const requested = typeof route.query.date === 'string' ? route.query.date : ''
    if (requested && ladder.historyDates.includes(requested)) {
      await selectDate(requested)
    } else if (ladder.historyDates.length) {
      await selectDate(ladder.historyDates[0])
    }
  } catch (e) {
    error.value = e instanceof Error ? e.message : '历史日期加载失败'
  }
})

const dates = computed(() => ladder.historyDates)
const trendMap = computed(() => {
  const map = new Map<string, { up: number; rate: number; highest: number }>()
  for (const point of ladder.trend) {
    map.set(point.qdate, { up: point.up, rate: point.rate, highest: point.highest })
  }
  return map
})

async function selectDate(date: string) {
  if (loading.value) return
  selected.value = date
  activeIndustry.value = ''
  loading.value = true
  error.value = ''
  snapshot.value = null
  emotion.value = null
  try {
    snapshot.value = await ladder.loadHistory(date)
    void loadEmotion(date)
  } catch (e) {
    error.value = e instanceof Error ? e.message : '该日期无数据'
  } finally {
    loading.value = false
  }
}

async function loadEmotion(date: string) {
  try {
    const res = await api.fetchZtEmotion(date)
    if (selected.value === date) emotion.value = res.emotion
  } catch {
    emotion.value = null
  }
}

function staticRow(stock: LimitUpStock): LadderLiveRow {
  return {
    stock,
    price: stock.price,
    pct: stock.change_pct,
    turnover: stock.turnover,
    opened: false,
    seal: null,
    ratio: 0,
    state: '',
    stateTone: '',
    sealTone: '',
  }
}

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
    if (!buckets.has(stock.boards)) buckets.set(stock.boards, [])
    buckets.get(stock.boards)!.push(staticRow(stock))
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
    .map(staticRow)
    .sort((a, b) => a.stock.first_seal.localeCompare(b.stock.first_seal)),
)

const brokenRows = computed(() =>
  filteredBroken.value.map(staticRow).sort((a, b) => b.stock.boards - a.stock.boards),
)

function weekday(qdate: string): string {
  if (qdate.length !== 8) return ''
  const date = new Date(
    `${qdate.slice(0, 4)}-${qdate.slice(4, 6)}-${qdate.slice(6)}T00:00:00`,
  )
  return ['周日', '周一', '周二', '周三', '周四', '周五', '周六'][date.getDay()]
}

function displayDate(qdate: string): string {
  if (qdate.length !== 8) return qdate
  return `${qdate.slice(4, 6)}-${qdate.slice(6)}`
}

async function reloadDates() {
  await ladder.loadHistoryDates()
  if (!selected.value && dates.value.length) await selectDate(dates.value[0])
  ui.notify('历史日期列表已刷新', 'success', 1500)
}
</script>

<template>
  <div class="history-view">
    <section class="panel head-panel">
      <div class="row wrap grow">
        <h2 class="page-title">历史复盘</h2>
        <span class="muted small">只读快照 · 不叠加实时行情 · 东财历史约保留一个月</span>
      </div>
      <div class="toolbar">
        <button class="btn btn-sm" @click="reloadDates">
          <AppIcon name="refresh" :size="14" />
          刷新列表
        </button>
        <button class="btn btn-sm btn-primary" @click="router.push('/emotion')">
          <AppIcon name="activity" :size="14" />
          情绪趋势
        </button>
      </div>
    </section>

    <div class="history-layout">
      <!-- 日期列表 -->
      <aside class="panel date-panel">
        <div class="panel-head">
          <div class="panel-title"><i class="dot" />交易日</div>
          <span class="panel-sub">{{ dates.length }} 天</span>
        </div>
        <div class="date-list">
          <button
            v-for="date in dates"
            :key="date"
            class="date-row"
            :class="{ active: selected === date }"
            @click="selectDate(date)"
          >
            <div class="date-main">
              <span class="date-text num">{{ displayDate(date) }}</span>
              <span class="weekday">{{ weekday(date) }}</span>
            </div>
            <div class="date-meta">
              <span v-if="trendMap.get(date)" class="up num">
                {{ trendMap.get(date)!.up }} 涨停
              </span>
              <span v-if="trendMap.get(date)" class="muted num">
                炸 {{ trendMap.get(date)!.rate.toFixed(0) }}%
              </span>
            </div>
          </button>
          <div v-if="!dates.length" class="empty-state" style="padding: 28px 10px">
            <div class="empty-icon">🗂️</div>
            <div>暂无历史快照</div>
            <div class="muted small">先打开一次连板梯队</div>
          </div>
        </div>
      </aside>

      <!-- 复盘内容 -->
      <div class="history-main">
        <section v-if="loading" class="panel loading-panel">
          <span class="spinner" style="width: 22px; height: 22px" />
          <span>正在加载 {{ selected }} 的梯队快照…</span>
        </section>

        <section v-else-if="error" class="panel error-panel">
          <AppIcon name="warning" :size="20" />
          <span>{{ error }}</span>
        </section>

        <section v-else-if="!selected" class="panel empty-panel">
          <div class="empty-state">
            <div class="empty-icon">📆</div>
            <div>从左侧选择一个交易日开始复盘</div>
          </div>
        </section>

        <template v-else-if="snapshot">
          <section class="panel date-summary">
            <div class="row wrap grow">
              <h3 class="summary-date num">{{ snapshot.qdate_display }}</h3>
              <span class="tag tag-gold">涨停 {{ snapshot.stats.up }}</span>
              <span class="tag tag-orange">炸板 {{ snapshot.stats.broken }}</span>
              <span class="tag tag-blue">最高 {{ snapshot.stats.highest }} 板</span>
              <span class="grow" />
              <select v-model="activeIndustry" class="field industry-select" title="按行业过滤梯队">
                <option value="">全部行业</option>
                <option v-for="ind in snapshot.industries" :key="ind.industry" :value="ind.industry">
                  {{ ind.industry }} · {{ ind.up }}
                </option>
              </select>
            </div>
            <span class="muted small">快照抓取于 {{ snapshot.fetched_at }} · 点击行查看个股详情</span>
          </section>

          <EmotionPanel :stats="snapshot.stats" :emotion="emotion" />

          <LadderBoard
            :groups="groups"
            :first="firstRows"
            :broken="brokenRows"
            :filter="activeIndustry"
            @open="(code, name) => ui.openDetail(code, name)"
          />
        </template>
      </div>
    </div>
  </div>
</template>

<style scoped>
.history-view {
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
.small {
  font-size: 11px;
}
.history-layout {
  display: grid;
  grid-template-columns: 200px minmax(0, 1fr);
  gap: 16px;
  align-items: start;
}
.date-panel {
  position: sticky;
  top: 86px;
}
.date-list {
  max-height: calc(100vh - 210px);
  overflow: auto;
  padding: 8px;
  display: flex;
  flex-direction: column;
  gap: 3px;
}
.date-row {
  display: flex;
  flex-direction: column;
  gap: 2px;
  width: 100%;
  padding: 8px 10px;
  border-radius: 8px;
  border: 1px solid transparent;
  background: transparent;
  text-align: left;
  transition: all 0.14s ease;
}
.date-row:hover {
  background: rgba(255, 255, 255, 0.04);
}
.date-row.active {
  border-color: rgba(86, 162, 255, 0.3);
  background: var(--blue-soft);
}
.date-main {
  display: flex;
  align-items: baseline;
  gap: 7px;
}
.date-text {
  font-size: 13px;
  font-weight: 600;
  color: var(--text);
}
.weekday {
  font-size: 10px;
  color: var(--text-3);
}
.date-meta {
  display: flex;
  gap: 9px;
  font-size: 10px;
}
.history-main {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.loading-panel,
.error-panel {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 24px 20px;
}
.error-panel {
  color: var(--orange);
}
.empty-panel {
  min-height: 320px;
}
.date-summary {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 16px;
  flex-wrap: wrap;
}
.summary-date {
  margin: 0;
  font-family: var(--mono);
  font-size: 16px;
  letter-spacing: 0.5px;
}
.industry-select {
  height: 30px;
  width: 170px;
  font-size: 11.5px;
}

@media (max-width: 820px) {
  .history-layout {
    grid-template-columns: 1fr;
  }
  .date-panel {
    position: static;
  }
  .date-list {
    flex-direction: row;
    overflow-x: auto;
    max-height: none;
  }
  .date-row {
    flex: 0 0 96px;
  }
}

@media (max-width: 720px) {
  .date-summary {
    flex-direction: column;
    align-items: flex-start;
    gap: 8px;
  }
  .date-summary .row {
    width: 100%;
  }
  .summary-date {
    white-space: nowrap;
  }
  .industry-select {
    width: 100%;
  }
  .date-row {
    flex: 0 0 112px;
  }
  .date-main,
  .date-meta {
    white-space: nowrap;
  }
  .date-meta {
    gap: 6px;
  }
}
</style>
