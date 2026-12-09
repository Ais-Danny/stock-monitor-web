<script setup lang="ts">
import { computed } from 'vue'
import type { IndustryStat } from '@/api/types'
import AppIcon from './AppIcon.vue'
import { fmtAmount } from '@/utils/format'

const props = defineProps<{
  industries: IndustryStat[]
  active: string
}>()

const emit = defineEmits<{ (e: 'pick', industry: string): void }>()

const maxUp = computed(() => Math.max(1, ...props.industries.map((item) => item.up)))
const rows = computed(() => props.industries.slice(0, 18))
</script>

<template>
  <section class="industry panel">
    <div class="panel-head">
      <div class="panel-title">
        <i class="dot" />
        板块热度
        <span class="panel-sub">按涨停数聚合</span>
      </div>
      <button v-if="active" class="btn btn-sm btn-ghost" @click="emit('pick', '')">
        <AppIcon name="close" :size="13" />
        全部
      </button>
    </div>

    <div class="industry-body">
      <button class="industry-all" :class="{ active: !active }" @click="emit('pick', '')">
        全部板块
        <span class="muted">{{ industries.length }} 个</span>
      </button>

      <div v-if="!rows.length" class="empty-state" style="padding: 28px 10px">
        今日暂无涨停板块
      </div>
      <div v-else class="industry-list">
        <button
          v-for="(item, index) in rows"
          :key="item.industry"
          class="industry-row"
          :class="{ active: active === item.industry }"
          @click="emit('pick', item.industry)"
        >
          <span class="rank num" :class="{ top: index < 3 }">{{ index + 1 }}</span>
          <div class="industry-main">
            <div class="industry-text">
              <span class="industry-name">{{ item.industry || '其他' }}</span>
              <span class="industry-meta num">
                <b class="up">{{ item.up }}</b> 涨停
                <template v-if="item.consecutive"> · {{ item.consecutive }} 连板</template>
              </span>
            </div>
            <div class="meter up">
              <i :style="{ width: `${(item.up / maxUp) * 100}%` }" />
            </div>
          </div>
          <span class="seal num muted">{{ fmtAmount(item.seal_fund) }}</span>
        </button>
      </div>
    </div>
  </section>
</template>

<style scoped>
.industry-body {
  padding: 10px 12px 12px;
}
.industry-all {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 10px;
  margin-bottom: 6px;
  border-radius: 8px;
  border: 1px solid var(--border);
  background: rgba(255, 255, 255, 0.025);
  color: var(--text-2);
  font-size: 12px;
  font-weight: 600;
  transition: all 0.14s ease;
}
.industry-all:hover {
  color: var(--text);
  border-color: var(--border-strong);
}
.industry-all.active {
  color: var(--blue);
  border-color: rgba(86, 162, 255, 0.3);
  background: var(--blue-soft);
}
.industry-list {
  display: flex;
  flex-direction: column;
  gap: 2px;
  max-height: 430px;
  overflow: auto;
}
.industry-row {
  display: flex;
  align-items: center;
  gap: 9px;
  width: 100%;
  padding: 7px 8px;
  border-radius: 8px;
  border: 1px solid transparent;
  background: transparent;
  text-align: left;
  transition: all 0.14s ease;
}
.industry-row:hover {
  background: rgba(255, 255, 255, 0.04);
}
.industry-row.active {
  border-color: rgba(86, 162, 255, 0.28);
  background: var(--blue-soft);
}
.rank {
  flex: 0 0 18px;
  text-align: center;
  font-size: 10.5px;
  color: var(--text-3);
}
.rank.top {
  color: var(--gold);
  font-weight: 700;
}
.industry-main {
  flex: 1;
  min-width: 0;
}
.industry-text {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
}
.industry-name {
  font-size: 12px;
  font-weight: 600;
  color: var(--text);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.industry-meta {
  flex: 0 0 auto;
  font-size: 10px;
  color: var(--text-3);
}
.industry-meta b {
  font-size: 11px;
}
.industry-main .meter {
  height: 3px;
  margin-top: 4px;
}
.seal {
  flex: 0 0 auto;
  width: 48px;
  text-align: right;
  font-size: 10px;
}
</style>
