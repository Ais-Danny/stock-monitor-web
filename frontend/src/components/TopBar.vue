<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import AppIcon from './AppIcon.vue'
import Sparkline from './Sparkline.vue'
import UserMenu from './UserMenu.vue'
import { useClock } from '@/composables/useClock'
import { useConfigStore } from '@/stores/config'
import { useQuotesStore } from '@/stores/quotes'
import { useUiStore } from '@/stores/ui'
import { fmtPct, fmtPrice, tone } from '@/utils/format'

const INDEX_CODES = ['sh000001', 'sz399001', 'sz399006', 'sh000688']
const SHORT_NAMES: Record<string, string> = {
  sh000001: '上证',
  sz399001: '深成',
  sz399006: '创业板',
  sh000688: '科创50',
}

const route = useRoute()
const quotes = useQuotesStore()
const config = useConfigStore()
const ui = useUiStore()
const { session, timeText } = useClock()

onMounted(() => quotes.setDemand('indices', INDEX_CODES))
onBeforeUnmount(() => quotes.clearDemand('indices'))

const indices = computed(() =>
  INDEX_CODES.map((code) => quotes.map[code]).filter(Boolean),
)
const title = computed(() => (route.meta.title as string) || 'A股监控')
const subtitle = computed(() => (route.meta.subtitle as string) || '')

async function onIntervalChange(event: Event) {
  const value = Number((event.target as HTMLSelectElement).value)
  try {
    await config.setInterval(value)
    ui.notify(`刷新间隔已改为 ${value / 1000} 秒`, 'success', 1600)
  } catch (e) {
    ui.notify(`保存失败：${e instanceof Error ? e.message : e}`, 'error')
  }
}
</script>

<template>
  <header class="topbar">
    <div class="heading">
      <h1>{{ title }}</h1>
      <span>{{ subtitle }}</span>
    </div>

    <div class="index-strip">
      <button
        v-for="q in indices"
        :key="q.prefixed"
        class="index-card"
        :class="tone(q.change_percent)"
        @click="ui.openDetail(q.prefixed, q.name)"
      >
        <div class="index-meta">
          <span class="index-name">{{ SHORT_NAMES[q.prefixed] || q.name }}</span>
          <span class="index-pct num">{{ fmtPct(q.change_percent) }}</span>
        </div>
        <div class="index-row">
          <span class="index-price num">{{ fmtPrice(q.now) }}</span>
          <Sparkline
            :data="quotes.historyOf(q.prefixed)"
            :width="58"
            :height="20"
            :tone="tone(q.change_percent)"
          />
        </div>
      </button>
      <div v-if="!indices.length" class="index-card placeholder">
        <div class="skeleton" style="height: 12px; width: 54px" />
        <div class="skeleton" style="height: 16px; width: 70px; margin-top: 6px" />
      </div>
    </div>

    <div class="controls">
      <span class="pill session" :class="`tone-${session.tone}`">
        <i class="live-dot" />
        {{ session.label }}
      </span>
      <span class="clock num" title="北京时间">{{ timeText }}</span>
      <select
        class="field interval-select"
        :value="config.intervalMs"
        title="行情刷新间隔（非交易时段自动降至 30 秒）"
        @change="onIntervalChange"
      >
        <option :value="1000">1s</option>
        <option :value="2000">2s</option>
        <option :value="3000">3s</option>
        <option :value="5000">5s</option>
        <option :value="10000">10s</option>
      </select>
      <button class="icon-btn" title="立即刷新行情" @click="ui.requestRefresh()">
        <AppIcon name="refresh" :size="17" :class="{ spin: quotes.polling }" />
      </button>
      <button class="btn btn-primary search-btn" @click="ui.openSearch()">
        <AppIcon name="search" :size="15" />
        <span class="search-label">搜索</span>
      </button>
      <UserMenu />
    </div>
  </header>
</template>

<style scoped>
.topbar {
  position: sticky;
  top: 0;
  z-index: 30;
  display: flex;
  align-items: center;
  gap: 18px;
  min-height: var(--topbar-h);
  padding: 10px 24px;
  border-bottom: 1px solid var(--border);
  background: rgba(8, 12, 18, 0.82);
  backdrop-filter: blur(18px);
}
.heading {
  display: flex;
  flex-direction: column;
  line-height: 1.2;
  flex: 0 0 auto;
  min-width: 128px;
}
.heading h1 {
  margin: 0;
  font-size: 17px;
  letter-spacing: 0.3px;
  white-space: nowrap;
}
.heading span {
  margin-top: 3px;
  color: var(--text-3);
  font-size: 10.5px;
  white-space: nowrap;
}

.index-strip {
  display: flex;
  align-items: stretch;
  gap: 8px;
  flex: 1;
  min-width: 0;
  overflow: hidden;
}
.index-card {
  flex: 1;
  min-width: 92px;
  max-width: 150px;
  padding: 6px 10px;
  border-radius: 10px;
  border: 1px solid var(--border);
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.035), rgba(255, 255, 255, 0.008));
  text-align: left;
  transition: border-color 0.16s ease, background 0.16s ease;
  overflow: hidden;
}
.index-card:hover {
  border-color: var(--border-strong);
  background: rgba(255, 255, 255, 0.055);
}
.index-card.up {
  border-color: rgba(255, 77, 94, 0.18);
}
.index-card.down {
  border-color: rgba(24, 201, 138, 0.16);
}
.index-card.placeholder {
  display: flex;
  flex-direction: column;
  justify-content: center;
}
.index-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
}
.index-name {
  color: var(--text-3);
  font-size: 10.5px;
  font-weight: 600;
  white-space: nowrap;
}
.index-pct {
  font-size: 10.5px;
  font-weight: 700;
}
.index-row {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 4px;
  margin-top: 1px;
}
.index-price {
  font-size: 14.5px;
  font-weight: 600;
  color: inherit;
  white-space: nowrap;
}

.controls {
  display: flex;
  align-items: center;
  gap: 8px;
  flex: 0 0 auto;
}
.clock {
  color: var(--text-2);
  font-size: 12.5px;
  min-width: 62px;
  text-align: center;
}
.interval-select {
  height: 34px;
  width: 68px;
  padding-left: 10px;
  font-family: var(--mono);
  font-size: 12px;
}
.search-btn {
  height: 34px;
}
.spin {
  animation: spin 0.9s linear infinite;
}

@media (max-width: 1280px) {
  .index-card {
    max-width: 118px;
  }
  .heading span {
    display: none;
  }
}
@media (max-width: 1080px) {
  .index-strip .index-card:nth-child(n + 3) {
    display: none;
  }
}
@media (max-width: 900px) {
  .topbar {
    flex-wrap: wrap;
    gap: 10px;
    padding: 10px 14px;
  }
  .index-strip {
    order: 3;
    flex-basis: 100%;
  }
  .controls {
    margin-left: auto;
  }
  .clock {
    display: none;
  }
}
@media (max-width: 620px) {
  .heading {
    min-width: 0;
  }
  .search-label {
    display: none;
  }
  .session {
    display: none;
  }
}
</style>
