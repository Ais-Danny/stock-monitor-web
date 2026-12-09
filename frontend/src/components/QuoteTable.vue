<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue'
import Sparkline from './Sparkline.vue'
import AppIcon from './AppIcon.vue'
import { useQuotesStore } from '@/stores/quotes'
import type { WatchRow, WatchSortKey } from '@/types/ui'
import { clamp, fmtAmount, fmtPct, fmtPrice, fmtSigned, tone } from '@/utils/format'

const props = defineProps<{
  rows: WatchRow[]
  manage: boolean
  sortKey: WatchSortKey
  sortDir: 'asc' | 'desc'
}>()

const emit = defineEmits<{
  (e: 'open', code: string, name: string): void
  (e: 'remove', code: string): void
  (e: 'sort', key: WatchSortKey): void
  (e: 'reorder', codes: string[]): void
}>()

const quotes = useQuotesStore()
const flash = ref<Record<string, 'up' | 'down'>>({})
const dragFrom = ref(-1)
const dragOver = ref(-1)
const prevPrices = new Map<string, number>()
const timers = new Map<string, number>()

watch(
  () => props.rows.map((row) => [row.prefixed, row.quote?.now ?? 0] as const),
  (items) => {
    for (const [code, price] of items) {
      const prev = prevPrices.get(code)
      if (prev && price && price !== prev) {
        const dir = price > prev ? 'up' : 'down'
        flash.value = { ...flash.value, [code]: dir }
        window.clearTimeout(timers.get(code))
        timers.set(
          code,
          window.setTimeout(() => {
            const next = { ...flash.value }
            delete next[code]
            flash.value = next
          }, 720),
        )
      }
      if (price) prevPrices.set(code, price)
    }
  },
)

onBeforeUnmount(() => {
  for (const timer of timers.values()) window.clearTimeout(timer)
  timers.clear()
})

function marketLabel(prefixed: string): string {
  if (prefixed.startsWith('sh')) return '沪'
  if (prefixed.startsWith('sz')) return '深'
  if (prefixed.startsWith('bj')) return '北'
  return ''
}

function indicator(key: WatchSortKey): string {
  if (props.sortKey !== key) return ''
  return props.sortDir === 'asc' ? '↑' : '↓'
}

function rowClass(row: WatchRow): Record<string, boolean> {
  const q = row.quote
  return {
    clickable: !props.manage,
    'row-limit-up': !!q?.is_limit_up,
    'row-limit-down': !!q?.is_limit_down,
    dragging: dragFrom.value >= 0 && props.rows[dragFrom.value]?.prefixed === row.prefixed,
    'drag-over': dragOver.value >= 0 && props.rows[dragOver.value]?.prefixed === row.prefixed,
  }
}

function distText(row: WatchRow): string {
  const q = row.quote
  if (!q || q.limit_up <= 0) return '—'
  if (q.is_limit_up) return '封板'
  return `${q.pct_to_limit_up.toFixed(2)}%`
}

function distTone(row: WatchRow): string {
  const q = row.quote
  if (!q || q.limit_up <= 0) return 'flat'
  if (q.is_limit_up) return 'gold'
  if (q.pct_to_limit_up < 3) return 'orange'
  return 'flat'
}

function distWidth(row: WatchRow): number {
  const q = row.quote
  if (!q || q.limit_up <= 0) return 0
  if (q.is_limit_up) return 100
  return clamp(100 - q.pct_to_limit_up * 10, 3, 100)
}

function pctTone(row: WatchRow): string {
  return row.quote ? tone(row.quote.change_percent) : 'flat'
}

function onDragStart(index: number, event: DragEvent) {
  if (!props.manage) return
  dragFrom.value = index
  event.dataTransfer?.setData('text/plain', String(index))
  if (event.dataTransfer) event.dataTransfer.effectAllowed = 'move'
}

function onDragOver(index: number) {
  if (!props.manage) return
  dragOver.value = index
}

function onDrop(index: number) {
  if (!props.manage || dragFrom.value < 0) return
  const from = dragFrom.value
  const codes = props.rows.map((row) => row.prefixed)
  const [moved] = codes.splice(from, 1)
  codes.splice(index, 0, moved)
  resetDrag()
  if (from !== index) emit('reorder', codes)
}

/** 触屏端没有 HTML5 拖拽，用上移/下移按钮完成排序 */
function move(index: number, delta: number) {
  const target = index + delta
  if (target < 0 || target >= props.rows.length) return
  const codes = props.rows.map((row) => row.prefixed)
  const [moved] = codes.splice(index, 1)
  codes.splice(target, 0, moved)
  emit('reorder', codes)
}

function resetDrag() {
  dragFrom.value = -1
  dragOver.value = -1
}
</script>

<template>
  <div class="table-wrap tall">
    <table class="data-table quote-table">
      <thead>
        <tr>
          <th v-if="manage" class="manage-col left">排序</th>
          <th class="left">代码</th>
          <th class="left">名称</th>
          <th class="sortable" @click="emit('sort', 'price')">最新价<span class="sort-arrow">{{ indicator('price') }}</span></th>
          <th class="hide-md left">走势</th>
          <th class="sortable" @click="emit('sort', 'pct')">涨跌幅<span class="sort-arrow">{{ indicator('pct') }}</span></th>
          <th class="sortable" @click="emit('sort', 'change')">涨跌额<span class="sort-arrow">{{ indicator('change') }}</span></th>
          <th class="sortable" @click="emit('sort', 'turnover')">换手率<span class="sort-arrow">{{ indicator('turnover') }}</span></th>
          <th class="sortable" @click="emit('sort', 'volr')">量比<span class="sort-arrow">{{ indicator('volr') }}</span></th>
          <th class="sortable" @click="emit('sort', 'dist')">距涨停<span class="sort-arrow">{{ indicator('dist') }}</span></th>
          <th class="sortable" @click="emit('sort', 'amount')">成交额<span class="sort-arrow">{{ indicator('amount') }}</span></th>
          <th class="left">梯队</th>
          <th class="action-col" />
        </tr>
      </thead>
      <tbody>
        <tr
          v-for="(row, index) in rows"
          :key="row.prefixed"
          :class="rowClass(row)"
          :draggable="manage"
          @dragstart="onDragStart(index, $event)"
          @dragover.prevent="onDragOver(index)"
          @dragleave="dragOver = -1"
          @drop.prevent="onDrop(index)"
          @dragend="resetDrag"
          @click="!manage && emit('open', row.prefixed, row.name)"
        >
          <td v-if="manage" class="manage-cell">
            <button
              class="row-action"
              title="上移"
              :disabled="index === 0"
              @click.stop="move(index, -1)"
            >
              <AppIcon name="arrowUp" :size="14" />
            </button>
            <button
              class="row-action"
              title="下移"
              :disabled="index === rows.length - 1"
              @click.stop="move(index, 1)"
            >
              <AppIcon name="arrowDown" :size="14" />
            </button>
            <button class="row-action danger" title="从自选删除" @click.stop="emit('remove', row.prefixed)">
              <AppIcon name="trash" :size="14" />
            </button>
          </td>

          <td class="left">
            <span class="code num">{{ row.code }}</span>
            <span class="market">{{ marketLabel(row.prefixed) }}</span>
          </td>

          <td class="left">
            <div class="name-cell">
              <span class="stock-name">{{ row.name }}</span>
              <span v-if="row.quote?.is_limit_up" class="mini-flag gold">涨停</span>
              <span v-else-if="row.quote?.is_limit_down" class="mini-flag down">跌停</span>
            </div>
          </td>

          <td>
            <span
              class="price num"
              :class="[pctTone(row), flash[row.prefixed] ? `flash-${flash[row.prefixed]}` : '']"
            >
              {{ row.quote ? fmtPrice(row.quote.now) : '—' }}
            </span>
          </td>

          <td class="hide-md left">
            <Sparkline
              :data="quotes.historyOf(row.prefixed)"
              :width="60"
              :height="18"
              :tone="row.quote ? tone(row.quote.change_percent) : 'flat'"
            />
          </td>

          <td>
            <div class="pct-cell">
              <span class="num bold" :class="pctTone(row)">
                {{ row.quote ? fmtPct(row.quote.change_percent) : '—' }}
              </span>
              <div class="meter" :class="pctTone(row)">
                <i :style="{ width: `${row.quote ? Math.min(100, Math.abs(row.quote.change_percent) * 10) : 0}%` }" />
              </div>
            </div>
          </td>

          <td class="num" :class="pctTone(row)">
            {{ row.quote ? fmtSigned(row.quote.change) : '—' }}
          </td>

          <td class="num dim">
            {{ row.quote ? `${row.quote.turnover_rate.toFixed(2)}%` : '—' }}
          </td>

          <td class="num dim">
            {{ row.quote ? row.quote.volume_ratio.toFixed(2) : '—' }}
          </td>

          <td>
            <div class="dist-cell" :class="distTone(row)">
              <span class="num">{{ distText(row) }}</span>
              <div class="meter" :class="distTone(row)">
                <i :style="{ width: `${distWidth(row)}%` }" />
              </div>
            </div>
          </td>

          <td class="num dim">
            {{ row.quote ? fmtAmount(row.quote.amount) : '—' }}
          </td>

          <td class="left">
            <span v-if="row.tag" class="tag" :class="`tag-${row.tag.tone}`">{{ row.tag.text }}</span>
            <span v-else class="muted">—</span>
          </td>

          <td class="action-cell">
            <button class="row-action" title="打开详情" @click.stop="emit('open', row.prefixed, row.name)">
              <AppIcon name="external" :size="14" />
            </button>
          </td>
        </tr>
      </tbody>
    </table>

    <div v-if="!rows.length" class="empty-state">
      <div class="empty-icon">📋</div>
      <div>暂无自选股</div>
      <div class="muted">点击右上角「搜索」按名称或代码添加</div>
    </div>
  </div>
</template>

<style scoped>
.quote-table {
  min-width: 980px;
}
.manage-col,
.manage-cell {
  width: 92px;
  padding-left: 8px !important;
  padding-right: 0 !important;
  color: var(--text-3);
  text-align: left;
}
.manage-cell {
  display: flex;
  align-items: center;
  gap: 2px;
}
.action-col {
  width: 44px;
}
.row-action:disabled {
  opacity: 0.3;
  cursor: not-allowed;
}
.code {
  font-size: 12.5px;
  color: var(--text-2);
  letter-spacing: 0.4px;
}
.market {
  margin-left: 5px;
  font-size: 9.5px;
  color: var(--text-3);
  border: 1px solid var(--border);
  border-radius: 4px;
  padding: 0 3px;
  vertical-align: 1px;
}
.name-cell {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
}
.stock-name {
  font-weight: 600;
  color: var(--text);
  max-width: 120px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.mini-flag {
  font-size: 9.5px;
  font-weight: 700;
  padding: 0 5px;
  border-radius: 4px;
  line-height: 16px;
}
.mini-flag.gold {
  color: var(--gold);
  background: var(--gold-soft);
}
.mini-flag.down {
  color: var(--down);
  background: var(--down-soft);
}
.price {
  display: inline-block;
  padding: 1px 5px;
  font-size: 13.5px;
  font-weight: 600;
}
.pct-cell {
  display: inline-flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 3px;
  min-width: 78px;
}
.pct-cell .meter {
  width: 64px;
  height: 3px;
}
.dist-cell {
  display: inline-flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 3px;
  min-width: 72px;
}
.dist-cell .meter {
  width: 58px;
  height: 3px;
}
.action-cell {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 4px;
  padding-right: 10px !important;
}
.row-action {
  display: inline-grid;
  place-items: center;
  width: 26px;
  height: 26px;
  border-radius: 7px;
  border: 1px solid transparent;
  background: transparent;
  color: var(--text-3);
  transition: all 0.14s ease;
}
.row-action:hover {
  color: var(--blue);
  background: var(--blue-soft);
}
.row-action.danger:hover {
  color: var(--up);
  background: var(--up-soft);
}
.hide-md {
  width: 72px;
}
@media (max-width: 1180px) {
  .hide-md {
    display: none;
  }
  .quote-table {
    min-width: 860px;
  }
}

@media (max-width: 720px) {
  .manage-col,
  .manage-cell {
    width: 104px;
  }
  .manage-cell .row-action,
  .action-cell .row-action {
    width: 30px;
    height: 30px;
  }
}
</style>
