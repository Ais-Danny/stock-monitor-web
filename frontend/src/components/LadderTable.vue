<script setup lang="ts">
import type { LadderLiveRow } from '@/types/ui'
import AppIcon from './AppIcon.vue'
import { fmtAmount, fmtPct, fmtPrice, tone } from '@/utils/format'

const props = defineProps<{
  rows: LadderLiveRow[]
  mode: 'consecutive' | 'first' | 'broken'
}>()

const emit = defineEmits<{ (e: 'open', code: string, name: string): void }>()

function boardTone(row: LadderLiveRow): string {
  if (row.stock.is_broken) return 'muted'
  if (row.stock.boards >= 3) return 'gold'
  if (row.stock.boards === 2) return 'orange'
  return 'blue'
}

function ratioText(row: LadderLiveRow): string {
  if (!row.ratio) return '—'
  if (row.ratio < 0.01) return '<1%'
  return `${(row.ratio * 100).toFixed(0)}%`
}

function sealText(row: LadderLiveRow): string {
  if (row.seal === null) return fmtAmount(row.stock.seal_fund)
  if (row.seal <= 0) return '0'
  return fmtAmount(row.seal)
}

function pctClass(row: LadderLiveRow): string {
  if (row.opened) return 'orange'
  return tone(row.pct)
}
</script>

<template>
  <div class="table-wrap">
    <table class="data-table ladder-table">
      <thead>
        <tr>
          <th class="left">代码</th>
          <th class="left">名称</th>
          <th>现价</th>
          <th>涨跌幅</th>
          <th>板数</th>
          <th>首封</th>
          <th v-if="mode === 'broken'">炸次</th>
          <th>封单</th>
          <th v-if="mode !== 'broken'">封成比</th>
          <th>换手</th>
          <th v-if="mode === 'broken'">振幅</th>
          <th class="left">状态</th>
          <th class="left">行业</th>
        </tr>
      </thead>
      <tbody>
        <tr
          v-for="row in rows"
          :key="row.stock.code"
          class="clickable"
          :class="{
            'row-opened': row.opened,
            'row-broken-row': row.stock.is_broken,
          }"
          @click="emit('open', row.stock.code, row.stock.name)"
        >
          <td class="left">
            <span class="code num">{{ row.stock.plain_code }}</span>
          </td>
          <td class="left">
            <span class="name">{{ row.stock.name }}</span>
          </td>
          <td class="num" :class="pctClass(row)">{{ fmtPrice(row.price) }}</td>
          <td>
            <span class="pct num bold" :class="pctClass(row)">{{ fmtPct(row.pct) }}</span>
          </td>
          <td>
            <span class="tag" :class="`tag-${boardTone(row)}`">{{ row.stock.board_label }}</span>
          </td>
          <td class="num dim">{{ row.stock.first_seal }}</td>
          <td v-if="mode === 'broken'" class="num orange">{{ row.stock.break_times }}</td>
          <td>
            <span
              class="seal num"
              :class="row.sealTone"
              :title="row.seal !== null ? '实时买一封单' : '涨停池快照封单'"
            >
              {{ sealText(row) }}
            </span>
          </td>
          <td v-if="mode !== 'broken'">
            <div class="ratio-cell">
              <span class="num" :class="row.ratio >= 0.05 ? 'gold' : 'dim'">{{ ratioText(row) }}</span>
              <div class="meter gold">
                <i :style="{ width: `${Math.min(100, row.ratio * 500)}%` }" />
              </div>
            </div>
          </td>
          <td class="num dim">{{ row.turnover.toFixed(2) }}%</td>
          <td v-if="mode === 'broken'" class="num dim">{{ row.stock.amplitude.toFixed(2) }}%</td>
          <td class="left">
            <span v-if="row.state" class="tag" :class="`tag-${row.stateTone || 'orange'}`">
              <AppIcon v-if="row.opened" name="warning" :size="10" />
              {{ row.state }}
            </span>
            <span v-else class="muted">—</span>
          </td>
          <td class="left">
            <span class="industry" :title="row.stock.industry">{{ row.stock.industry || '—' }}</span>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<style scoped>
.ladder-table {
  min-width: 900px;
  font-size: 12.5px;
}
.ladder-table thead th {
  padding-top: 8px;
  padding-bottom: 8px;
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
.seal {
  font-size: 12px;
}
.ratio-cell {
  display: inline-flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 3px;
  min-width: 52px;
}
.ratio-cell .meter {
  width: 46px;
  height: 3px;
}
.industry {
  display: inline-block;
  max-width: 92px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: var(--text-2);
  font-size: 11.5px;
}
.row-broken-row td {
  color: var(--text-2);
}
</style>
