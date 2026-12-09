<script setup lang="ts">
import { computed, ref } from 'vue'
import * as api from '@/api/client'
import AppIcon from '@/components/AppIcon.vue'
import { usePolling } from '@/composables/usePolling'
import { useUiStore } from '@/stores/ui'
import type { RankingRow } from '@/api/types'
import {
  fmtAmount,
  fmtClock,
  fmtPct,
  fmtPrice,
  tone,
} from '@/utils/format'
import { effectiveInterval } from '@/utils/market'

const ui = useUiStore()
const rows = ref<RankingRow[]>([])

const { refresh, lastUpdated, running, error } = usePolling(
  async () => {
    const res = await api.fetchRanking(60)
    if (res.rows.length) rows.value = res.rows
    else if (!rows.value.length) {
      throw new Error('涨速榜暂无数据，稍后自动重试')
    }
  },
  () => effectiveInterval(5000),
)

const top3 = computed(() => rows.value.slice(0, 3))
const maxSpeed = computed(() =>
  Math.max(0.1, ...rows.value.map((row) => Math.abs(row.speed))),
)
const avgSpeed = computed(() => {
  if (!rows.value.length) return 0
  return rows.value.reduce((sum, row) => sum + row.speed, 0) / rows.value.length
})
const amountSum = computed(() => rows.value.reduce((sum, row) => sum + row.amount, 0))
const updatedText = computed(() =>
  lastUpdated.value ? fmtClock(lastUpdated.value) : '—',
)

function speedWidth(speed: number): string {
  return `${Math.min(100, (Math.abs(speed) / maxSpeed.value) * 100)}%`
}
</script>

<template>
  <div class="ranking-view">
    <section class="panel head-panel">
      <div class="row wrap grow">
        <h2 class="page-title">市场异动 · 5 分钟涨速榜</h2>
        <span class="pill" :class="error ? 'tone-muted' : 'tone-up'">
          <i class="live-dot" />
          {{ error ? '接口异常，自动重试中' : `更新 ${updatedText}` }}
        </span>
        <span class="muted small">全市场 A 股按 5 分钟涨速降序 · 东财 clist</span>
      </div>
      <button class="icon-btn" title="立即刷新" :disabled="running" @click="refresh">
        <AppIcon name="refresh" :size="16" :class="{ spin: running }" />
      </button>
    </section>

    <div v-if="top3.length" class="grid-stats">
      <div v-for="(row, index) in top3" :key="row.code" class="speed-card" :class="`rank-${index + 1}`">
        <div class="speed-rank num">TOP {{ index + 1 }}</div>
        <div class="speed-name">
          {{ row.name }}
          <span class="muted num">{{ row.plain_code }}</span>
        </div>
        <div class="speed-value num">{{ fmtPct(row.speed) }}</div>
        <div class="speed-sub">
          <span :class="tone(row.pct)">{{ fmtPct(row.pct) }}</span>
          <span class="muted">5 分钟涨速</span>
        </div>
        <div class="speed-glow" />
      </div>
    </div>

    <section class="panel table-panel">
      <div class="panel-head">
        <div class="panel-title">
          <i class="dot" />
          涨速榜
          <span class="panel-sub">{{ rows.length }} 只 · 平均涨速 {{ fmtPct(avgSpeed) }}</span>
        </div>
        <div class="row muted small">
          <span>成交额合计 {{ fmtAmount(amountSum) }}</span>
        </div>
      </div>
      <div class="table-wrap tall">
        <table class="data-table ranking-table">
          <thead>
            <tr>
              <th class="left">#</th>
              <th class="left">代码</th>
              <th class="left">名称</th>
              <th>现价</th>
              <th>涨跌幅</th>
              <th>5 分钟涨速</th>
              <th>成交额</th>
              <th class="left">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="(row, index) in rows"
              :key="row.code"
              class="clickable"
              :class="{ 'row-limit-up': row.pct >= 9.8 }"
              @click="ui.openDetail(row.code, row.name)"
            >
              <td class="left">
                <span class="rank-num num" :class="{ top: index < 3 }">{{ index + 1 }}</span>
              </td>
              <td class="left"><span class="code num">{{ row.plain_code }}</span></td>
              <td class="left"><span class="name">{{ row.name }}</span></td>
              <td class="num" :class="tone(row.pct)">{{ fmtPrice(row.price) }}</td>
              <td>
                <span class="num bold" :class="tone(row.pct)">{{ fmtPct(row.pct) }}</span>
              </td>
              <td>
                <div class="speed-cell">
                  <span class="num bold" :class="row.speed >= 0 ? 'up' : 'down'">{{ fmtPct(row.speed) }}</span>
                  <div class="meter" :class="row.speed >= 0 ? 'up' : 'down'">
                    <i :style="{ width: speedWidth(row.speed) }" />
                  </div>
                </div>
              </td>
              <td class="num dim">{{ fmtAmount(row.amount) }}</td>
              <td class="left">
                <button class="btn btn-sm btn-ghost" @click.stop="ui.openDetail(row.code, row.name)">
                  <AppIcon name="external" :size="13" />
                  详情
                </button>
              </td>
            </tr>
          </tbody>
        </table>
        <div v-if="!rows.length" class="empty-state">
          <div class="empty-icon">⚡</div>
          <div>{{ error || '涨速榜加载中…' }}</div>
        </div>
      </div>
    </section>
  </div>
</template>

<style scoped>
.ranking-view {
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
.speed-card {
  position: relative;
  padding: 14px 16px;
  border-radius: 12px;
  border: 1px solid var(--border);
  background: linear-gradient(150deg, rgba(255, 255, 255, 0.05), rgba(255, 255, 255, 0.012));
  overflow: hidden;
  isolation: isolate;
}
.speed-card.rank-1 {
  border-color: rgba(244, 201, 107, 0.32);
  background: linear-gradient(150deg, rgba(244, 201, 107, 0.13), rgba(255, 255, 255, 0.01));
}
.speed-card.rank-2 {
  border-color: rgba(86, 162, 255, 0.26);
}
.speed-card.rank-3 {
  border-color: rgba(255, 150, 56, 0.24);
}
.speed-rank {
  font-size: 9.5px;
  font-weight: 700;
  letter-spacing: 1.4px;
  color: var(--text-3);
}
.rank-1 .speed-rank {
  color: var(--gold);
}
.speed-name {
  display: flex;
  align-items: baseline;
  gap: 7px;
  margin-top: 5px;
  font-size: 14px;
  font-weight: 700;
}
.speed-name .muted {
  font-size: 10px;
  font-weight: 500;
}
.speed-value {
  margin-top: 3px;
  font-size: 26px;
  font-weight: 700;
  color: var(--up);
}
.speed-sub {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 2px;
  font-size: 10.5px;
}
.speed-glow {
  position: absolute;
  right: -26px;
  top: -26px;
  width: 100px;
  height: 100px;
  border-radius: 50%;
  background: currentColor;
  color: var(--up);
  opacity: 0.07;
  filter: blur(22px);
  z-index: -1;
}
.placeholder {
  display: flex;
  flex-direction: column;
  justify-content: center;
  min-height: 110px;
}
.ranking-table {
  min-width: 820px;
}
.code {
  color: var(--text-3);
  font-size: 11.5px;
}
.name {
  font-weight: 600;
}
.rank-num {
  display: inline-grid;
  place-items: center;
  width: 22px;
  height: 22px;
  border-radius: 6px;
  font-size: 10.5px;
  color: var(--text-3);
  background: rgba(255, 255, 255, 0.04);
}
.rank-num.top {
  color: #07111f;
  background: var(--gold);
  font-weight: 700;
}
.speed-cell {
  display: inline-flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 3px;
  min-width: 84px;
}
.speed-cell .meter {
  width: 72px;
  height: 3px;
}
.spin {
  animation: spin 0.9s linear infinite;
}

@media (max-width: 720px) {
  .ranking-view .grid-stats {
    display: flex;
    gap: 8px;
    overflow-x: auto;
    padding-bottom: 2px;
  }
  .speed-card,
  .speed-card.placeholder {
    flex: 0 0 168px;
  }
}
</style>
