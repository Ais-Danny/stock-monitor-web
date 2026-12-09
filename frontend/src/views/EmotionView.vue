<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import BaseChart from '@/components/BaseChart.vue'
import StatTile from '@/components/StatTile.vue'
import AppIcon from '@/components/AppIcon.vue'
import { useLadderStore } from '@/stores/ladder'
import { useUiStore } from '@/stores/ui'
import { buildEmotionOption } from '@/utils/charts'
import { fmtPercent, tone } from '@/utils/format'
import type { TrendPoint } from '@/api/types'

const ladder = useLadderStore()
const ui = useUiStore()
const router = useRouter()

const error = ref('')

onMounted(async () => {
  await refresh(false)
})

async function refresh(notify = true) {
  try {
    await ladder.loadTrend()
    error.value = ''
    if (notify) ui.notify(`已更新 ${ladder.trend.length} 个交易日`, 'success', 1400)
  } catch (e) {
    error.value = e instanceof Error ? e.message : '趋势加载失败'
  }
}

const trend = computed(() => ladder.trend)
const latest = computed<TrendPoint | null>(() => trend.value[trend.value.length - 1] ?? null)
const previous = computed<TrendPoint | null>(() => trend.value[trend.value.length - 2] ?? null)
const chartOption = computed(() => buildEmotionOption(trend.value))
const recent = computed(() => [...trend.value].reverse().slice(0, 12))

function delta(
  current: number | null,
  prev: number | null,
  suffix = '',
  digits = 1,
): string {
  if (current === null || prev === null || !Number.isFinite(current) || !Number.isFinite(prev)) {
    return '暂无对比数据'
  }
  const diff = current - prev
  const sign = diff > 0 ? '+' : ''
  return `较前日 ${sign}${diff.toFixed(digits)}${suffix}`
}

const insight = computed(() => {
  const row = latest.value
  const prev = previous.value
  if (!row) return ''
  const parts: string[] = []
  if (row.promo !== null) {
    if (row.promo >= 35) parts.push('晋级率处于高位，接力情绪偏强')
    else if (row.promo <= 15) parts.push('晋级率偏低，接力意愿弱，注意亏钱效应')
    else parts.push('晋级率处于中性区间')
  }
  if (prev) {
    if (row.highest > prev.highest) parts.push(`最高板由 ${prev.highest} 升至 ${row.highest}，高度打开`)
    else if (row.highest < prev.highest) parts.push(`最高板由 ${prev.highest} 降至 ${row.highest}，高度压缩`)
    if (row.rate > prev.rate + 5) parts.push('炸板率上升，封板质量变差')
    else if (row.rate < prev.rate - 5) parts.push('炸板率下降，封板质量改善')
  }
  return parts.join('；')
})

function openHistory(qdate: string) {
  router.push({ path: '/history', query: { date: qdate } })
}
</script>

<template>
  <div class="emotion-view">
    <section class="panel head-panel">
      <div class="row wrap grow">
        <h2 class="page-title">情绪周期</h2>
        <span class="muted small">把 cache 中每天的快照串成趋势 · 共 {{ trend.length }} 个交易日</span>
      </div>
      <div class="toolbar">
        <button class="btn btn-sm" :disabled="ladder.trendLoading" @click="refresh(true)">
          <span v-if="ladder.trendLoading" class="spinner" />
          <AppIcon v-else name="refresh" :size="14" />
          刷新
        </button>
        <button class="btn btn-sm" @click="router.push('/ladder')">
          <AppIcon name="layers" :size="14" />
          连板梯队
        </button>
      </div>
    </section>

    <section v-if="error" class="panel error-panel">
      <AppIcon name="warning" :size="20" />
      <span>{{ error }}</span>
    </section>

    <template v-if="latest">
      <div class="grid-stats">
        <StatTile
          label="最新涨停家数"
          :value="latest.up"
          unit="只"
          tone="up"
          accent
          size="lg"
        >
          <template #icon><AppIcon name="fire" :size="16" /></template>
          {{ delta(latest.up, previous?.up ?? null, ' 只', 0) }}
        </StatTile>
        <StatTile
          label="最新炸板率"
          :value="fmtPercent(latest.rate, 1)"
          tone="orange"
          accent
          size="lg"
        >
          <template #icon><AppIcon name="warning" :size="16" /></template>
          {{ delta(latest.rate, previous?.rate ?? null, '%') }}
        </StatTile>
        <StatTile
          label="最高板"
          :value="latest.highest"
          unit="板"
          tone="gold"
          accent
          size="lg"
        >
          <template #icon><AppIcon name="layers" :size="16" /></template>
          {{ delta(latest.highest, previous?.highest ?? null, ' 板', 0) }}
        </StatTile>
        <StatTile
          label="晋级率"
          :value="latest.promo === null ? '—' : fmtPercent(latest.promo, 1)"
          :tone="latest.promo === null ? 'muted' : 'blue'"
          accent
          size="lg"
        >
          <template #icon><AppIcon name="activity" :size="16" /></template>
          <template v-if="latest.promo !== null">
            {{ latest.promo_hit }} / {{ latest.promo_total }} · {{ delta(latest.promo, previous?.promo ?? null, '%') }}
          </template>
          <template v-else>昨日快照缺失，无法计算</template>
        </StatTile>
      </div>

      <section class="panel chart-panel">
        <div class="panel-head">
          <div class="panel-title">
            <i class="dot gold-dot" />
            情绪周期趋势
            <span class="panel-sub chart-legend-text">
              <span class="legend-up">涨停家数（柱）</span>
              <span class="legend-sep">·</span>
              <span class="legend-orange">炸板率（橙线）</span>
              <span class="legend-sep">·</span>
              <span class="legend-gold">最高板（金线）</span>
              <span class="legend-sep">·</span>
              <span class="legend-blue">晋级率（蓝虚线）</span>
            </span>
          </div>
          <span v-if="insight" class="insight">{{ insight }}</span>
        </div>
        <div class="chart-body">
          <BaseChart :option="chartOption" height="470px" />
        </div>
      </section>

      <section class="panel table-panel">
        <div class="panel-head">
          <div class="panel-title">
            <i class="dot" />
            最近交易日明细
            <span class="panel-sub">点击行回看当日梯队</span>
          </div>
        </div>
        <div class="table-wrap">
          <table class="data-table emotion-table">
            <thead>
              <tr>
                <th class="left">交易日</th>
                <th>涨停家数</th>
                <th>炸板家数</th>
                <th>炸板率</th>
                <th>最高板</th>
                <th>晋级率</th>
                <th>晋级命中</th>
                <th class="left">操作</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in recent"
                :key="row.qdate"
                class="clickable"
                @click="openHistory(row.qdate)"
              >
                <td class="left num">{{ row.qdate_display }}</td>
                <td class="num up bold">{{ row.up }}</td>
                <td class="num orange">{{ row.broken }}</td>
                <td class="num" :class="row.rate >= 30 ? 'orange' : 'dim'">{{ fmtPercent(row.rate, 1) }}</td>
                <td class="num gold bold">{{ row.highest }} 板</td>
                <td class="num" :class="row.promo === null ? 'muted' : 'blue'">
                  {{ row.promo === null ? '—' : fmtPercent(row.promo, 1) }}
                </td>
                <td class="num dim">
                  {{ row.promo_total ? `${row.promo_hit}/${row.promo_total}` : '—' }}
                </td>
                <td class="left">
                  <span class="link">回看复盘 →</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </template>

    <section v-else-if="!ladder.trendLoading" class="panel empty-panel">
      <div class="empty-state">
        <div class="empty-icon">🌡️</div>
        <div>暂无历史快照</div>
        <div class="muted">先打开几次连板梯队，缓存积累后这里会形成情绪周期曲线</div>
        <button class="btn btn-primary mt-8" @click="router.push('/ladder')">去加载连板梯队</button>
      </div>
    </section>

    <section v-else class="panel loading-panel">
      <span class="spinner" style="width: 22px; height: 22px" />
      <span>正在汇总历史快照…</span>
    </section>
  </div>
</template>

<style scoped>
.emotion-view {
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
.error-panel,
.loading-panel {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 24px 20px;
}
.error-panel {
  color: var(--orange);
}
.gold-dot {
  background: var(--gold) !important;
  box-shadow: 0 0 10px var(--gold) !important;
}
.chart-legend-text {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  flex-wrap: wrap;
}
.legend-up {
  color: var(--up);
  font-weight: 700;
}
.legend-orange {
  color: var(--orange);
  font-weight: 700;
}
.legend-gold {
  color: var(--gold);
  font-weight: 700;
}
.legend-blue {
  color: var(--blue);
  font-weight: 700;
}
.legend-sep {
  color: var(--text-3);
  font-weight: 400;
}
.insight {
  color: var(--text-3);
  font-size: 11px;
  max-width: 48%;
  text-align: right;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.chart-body {
  padding: 8px 10px 4px;
}
.emotion-table {
  min-width: 760px;
}
.link {
  color: var(--blue);
  font-size: 11.5px;
}
.empty-panel {
  min-height: 360px;
}

@media (max-width: 720px) {
  .insight {
    display: none;
  }
}
</style>
