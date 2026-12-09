<script setup lang="ts">
import { computed, ref } from 'vue'
import type { LadderLiveRow } from '@/types/ui'
import LadderTable from './LadderTable.vue'
import AppIcon from './AppIcon.vue'
import { fmtAmount } from '@/utils/format'

interface Group {
  boards: number
  rows: LadderLiveRow[]
}

const props = defineProps<{
  groups: Group[]
  first: LadderLiveRow[]
  broken: LadderLiveRow[]
  filter: string
}>()

const emit = defineEmits<{ (e: 'open', code: string, name: string): void }>()

const collapsed = ref<Set<string>>(new Set())

function toggle(key: string) {
  const next = new Set(collapsed.value)
  if (next.has(key)) next.delete(key)
  else next.add(key)
  collapsed.value = next
}

function avgPct(rows: LadderLiveRow[]): number {
  if (!rows.length) return 0
  return rows.reduce((sum, row) => sum + row.pct, 0) / rows.length
}

function sealSum(rows: LadderLiveRow[]): number {
  return rows.reduce(
    (sum, row) => sum + (row.seal !== null ? row.seal : row.stock.seal_fund),
    0,
  )
}

const totalConsecutive = computed(() =>
  props.groups.reduce((sum, group) => sum + group.rows.length, 0),
)
</script>

<template>
  <div class="ladder-board">
    <div v-if="filter" class="filter-banner">
      <AppIcon name="filter" :size="13" />
      当前仅显示「{{ filter }}」板块
      <span class="muted">· 共 {{ totalConsecutive + first.length + broken.length }} 只</span>
    </div>

    <!-- 连板梯队 -->
    <section class="group">
      <div class="group-head">
        <span class="board-badge gold">连板梯队</span>
        <span class="group-count">{{ totalConsecutive }} 只</span>
        <span class="group-stat muted">按板数从高到低分层</span>
      </div>

      <div v-if="!groups.length" class="group-empty">今日无连板（或该板块无连板）</div>
      <template v-else>
        <div v-for="group in groups" :key="`g-${group.boards}`" class="board-group">
          <div class="board-group-head" @click="toggle(`g-${group.boards}`)">
            <span class="height-badge" :class="group.boards >= 3 ? 'gold' : 'orange'">
              {{ group.boards }}<small>板</small>
            </span>
            <span class="board-group-count">{{ group.rows.length }} 只</span>
            <span class="board-group-stat">
              平均 <b class="num" :class="avgPct(group.rows) >= 0 ? 'up' : 'down'">{{ avgPct(group.rows).toFixed(2) }}%</b>
              · 封单 <b class="num gold">{{ fmtAmount(sealSum(group.rows)) }}</b>
            </span>
            <span class="grow" />
            <AppIcon
              name="chevron"
              :size="15"
              class="chevron"
              :class="{ collapsed: collapsed.has(`g-${group.boards}`) }"
            />
          </div>
          <LadderTable
            v-if="!collapsed.has(`g-${group.boards}`)"
            :rows="group.rows"
            mode="consecutive"
            @open="(code, name) => emit('open', code, name)"
          />
        </div>
      </template>
    </section>

    <!-- 首板 -->
    <section class="group">
      <div class="group-head">
        <span class="board-badge blue">首板</span>
        <span class="group-count">{{ first.length }} 只</span>
        <span class="group-stat muted">
          平均 <b class="num" :class="avgPct(first) >= 0 ? 'up' : 'down'">{{ avgPct(first).toFixed(2) }}%</b>
          · 封单 <b class="num gold">{{ fmtAmount(sealSum(first)) }}</b>
        </span>
        <span class="grow" />
        <button class="collapse-link" @click="toggle('first')">
          {{ collapsed.has('first') ? '展开' : '收起' }}
        </button>
      </div>
      <div v-if="!first.length" class="group-empty">今日无首板（或该板块无首板）</div>
      <LadderTable
        v-else-if="!collapsed.has('first')"
        :rows="first"
        mode="first"
        @open="(code, name) => emit('open', code, name)"
      />
    </section>

    <!-- 炸板池 -->
    <section class="group">
      <div class="group-head">
        <span class="board-badge muted">炸板池</span>
        <span class="group-count">{{ broken.length }} 只</span>
        <span class="group-stat muted">
          平均 <b class="num" :class="avgPct(broken) >= 0 ? 'up' : 'down'">{{ avgPct(broken).toFixed(2) }}%</b>
          · 封板失败勿追高
        </span>
        <span class="grow" />
        <button class="collapse-link" @click="toggle('broken')">
          {{ collapsed.has('broken') ? '展开' : '收起' }}
        </button>
      </div>
      <div v-if="!broken.length" class="group-empty">今日无炸板（或该板块无炸板）</div>
      <LadderTable
        v-else-if="!collapsed.has('broken')"
        :rows="broken"
        mode="broken"
        @open="(code, name) => emit('open', code, name)"
      />
    </section>
  </div>
</template>

<style scoped>
.ladder-board {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.filter-banner {
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 8px 12px;
  border-radius: 9px;
  border: 1px solid rgba(86, 162, 255, 0.24);
  background: var(--blue-soft);
  color: var(--blue);
  font-size: 12px;
  font-weight: 600;
}
.group {
  border: 1px solid var(--border);
  border-radius: var(--radius);
  background: linear-gradient(180deg, rgba(24, 32, 46, 0.6), rgba(14, 19, 29, 0.8));
  overflow: hidden;
}
.group-head {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 11px 14px;
  border-bottom: 1px solid var(--border);
  background: rgba(255, 255, 255, 0.022);
}
.board-badge {
  padding: 3px 10px;
  border-radius: 7px;
  font-size: 12px;
  font-weight: 800;
  letter-spacing: 0.4px;
}
.board-badge.gold {
  color: var(--gold);
  background: var(--gold-soft);
}
.board-badge.blue {
  color: var(--blue);
  background: var(--blue-soft);
}
.board-badge.muted {
  color: var(--text-2);
  background: rgba(154, 167, 186, 0.1);
}
.group-count {
  font-family: var(--mono);
  color: var(--text-2);
  font-size: 12px;
  font-weight: 700;
}
.group-stat {
  font-size: 11.5px;
}
.group-empty {
  padding: 18px 14px;
  color: var(--text-3);
  font-size: 12px;
}
.board-group + .board-group {
  border-top: 1px solid rgba(132, 152, 184, 0.08);
}
.board-group-head {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 14px;
  cursor: pointer;
  user-select: none;
  background: rgba(244, 201, 107, 0.035);
  transition: background 0.14s ease;
}
.board-group-head:hover {
  background: rgba(244, 201, 107, 0.07);
}
.height-badge {
  display: inline-flex;
  align-items: baseline;
  gap: 1px;
  padding: 2px 8px;
  border-radius: 6px;
  font-family: var(--mono);
  font-size: 14px;
  font-weight: 800;
}
.height-badge small {
  font-family: var(--sans);
  font-size: 9.5px;
  font-weight: 600;
  opacity: 0.8;
}
.height-badge.gold {
  color: var(--gold);
  background: var(--gold-soft);
}
.height-badge.orange {
  color: var(--orange);
  background: var(--orange-soft);
}
.board-group-count {
  font-family: var(--mono);
  font-size: 11.5px;
  color: var(--text-2);
}
.board-group-stat {
  font-size: 11px;
  color: var(--text-3);
}
.chevron {
  color: var(--text-3);
  transition: transform 0.2s ease;
}
.chevron.collapsed {
  transform: rotate(-90deg);
}
.collapse-link {
  border: none;
  background: transparent;
  color: var(--text-3);
  font-size: 11px;
  padding: 2px 4px;
}
.collapse-link:hover {
  color: var(--blue);
}
</style>
