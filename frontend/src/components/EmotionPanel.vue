<script setup lang="ts">
import { computed } from 'vue'
import type { Emotion, ZtStats } from '@/api/types'
import StatTile from './StatTile.vue'
import MiniGauge from './MiniGauge.vue'
import AppIcon from './AppIcon.vue'
import { fmtAmount, fmtPercent } from '@/utils/format'

const props = withDefaults(
  defineProps<{
    stats: ZtStats
    emotion: Emotion | null
    emotionLoading?: boolean
    filter?: string
  }>(),
  { emotionLoading: false, filter: '' },
)

const promo = computed(() => props.emotion?.promo_rate ?? null)
const promoSub = computed(() => {
  if (props.emotionLoading) return '加载中…'
  if (!props.emotion || props.emotion.prev_total === 0) return '昨日数据不足'
  return `${props.emotion.hit} / ${props.emotion.prev_total} 续板`
})

const bucketColors = ['var(--gold)', 'var(--orange)', 'var(--blue)', 'var(--purple)']
const bucketTotal = computed(() =>
  props.stats.seal_buckets.reduce((sum, item) => sum + item.count, 0),
)
const buckets = computed(() =>
  props.stats.seal_buckets.map((item, index) => ({
    ...item,
    color: bucketColors[index] ?? 'var(--text-3)',
    width: bucketTotal.value ? (item.count / bucketTotal.value) * 100 : 0,
  })),
)
</script>

<template>
  <section class="emotion panel">
    <div class="panel-head">
      <div class="panel-title">
        <i class="dot gold-dot" />
        情绪面板
        <span class="panel-sub">涨停结构 · 炸板率 · 晋级率 · 首封分布</span>
      </div>
      <div class="row wrap">
        <span v-if="filter" class="tag tag-blue">
          <AppIcon name="filter" :size="11" />
          过滤：{{ filter }}
        </span>
        <span class="tag tag-muted">涨停+炸板 {{ stats.total }} 只</span>
      </div>
    </div>

    <div class="emotion-body">
      <div class="kpi-grid">
        <StatTile label="涨停家数" :value="stats.up" unit="只" tone="up" accent>
          <template #icon><AppIcon name="fire" :size="15" /></template>
          连板 {{ stats.consecutive }} · 首板 {{ stats.first_board }}
        </StatTile>

        <StatTile label="炸板家数" :value="stats.broken" unit="只" tone="orange" accent>
          <template #icon><AppIcon name="warning" :size="15" /></template>
          炸板率 {{ fmtPercent(stats.broken_rate, 1) }}
        </StatTile>

        <StatTile label="最高板" :value="stats.highest" unit="板" tone="gold" accent>
          <template #icon><AppIcon name="layers" :size="15" /></template>
          封单合计 {{ fmtAmount(stats.seal_total) }}
        </StatTile>

        <StatTile
          label="昨涨停今晋级"
          :value="promo === null ? '—' : `${promo.toFixed(1)}%`"
          tone="blue"
          accent
        >
          <template #icon><AppIcon name="activity" :size="15" /></template>
          {{ promoSub }}
        </StatTile>
      </div>

      <div class="gauge-grid">
        <MiniGauge
          :value="stats.broken_rate"
          label="炸板率"
          tone="orange"
          :hint="`炸板 ${stats.broken} / 样本 ${stats.total}`"
        />
        <MiniGauge
          :value="promo"
          label="晋级率"
          tone="blue"
          :hint="emotion?.prev_qdate_display ? `对比 ${emotion.prev_qdate_display}` : '昨日涨停→今日续板'"
        />
      </div>
    </div>

    <div class="seal-dist">
      <div class="seal-head">
        <span>首封时间分布</span>
        <span class="muted">共 {{ bucketTotal }} 只 · 封板越早越强</span>
      </div>
      <div class="seal-bar">
        <i
          v-for="bucket in buckets"
          :key="bucket.label"
          :style="{ width: `${bucket.width}%`, background: bucket.color }"
          :title="`${bucket.label}：${bucket.count} 只`"
        />
      </div>
      <div class="seal-legend">
        <span v-for="bucket in buckets" :key="bucket.label" class="seal-item">
          <i :style="{ background: bucket.color }" />
          {{ bucket.label }}
          <b class="num">{{ bucket.count }}</b>
        </span>
      </div>
    </div>
  </section>
</template>

<style scoped>
.emotion {
  overflow: visible;
}
.gold-dot {
  background: var(--gold) !important;
  box-shadow: 0 0 10px var(--gold) !important;
}
.emotion-body {
  display: flex;
  gap: 18px;
  padding: 16px 18px 4px;
}
.kpi-grid {
  flex: 1;
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 11px;
}
.gauge-grid {
  flex: 0 0 220px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 14px;
  border-left: 1px solid var(--border);
  padding-left: 16px;
}
.seal-dist {
  padding: 12px 18px 16px;
}
.seal-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--text-2);
  margin-bottom: 7px;
}
.seal-head .muted {
  font-weight: 500;
  font-size: 10.5px;
}
.seal-bar {
  display: flex;
  height: 9px;
  border-radius: 99px;
  overflow: hidden;
  background: rgba(255, 255, 255, 0.05);
}
.seal-bar i {
  display: block;
  height: 100%;
  transition: width 0.45s ease;
  min-width: 0;
}
.seal-bar i + i {
  box-shadow: -1px 0 0 rgba(0, 0, 0, 0.35);
}
.seal-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  margin-top: 9px;
  color: var(--text-3);
  font-size: 11px;
}
.seal-item {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}
.seal-item i {
  width: 8px;
  height: 8px;
  border-radius: 2px;
}
.seal-item b {
  color: var(--text-2);
}

@media (max-width: 1280px) {
  .emotion-body {
    flex-direction: column;
  }
  .gauge-grid {
    flex: auto;
    border-left: none;
    padding-left: 0;
    padding-bottom: 8px;
    justify-content: flex-start;
    gap: 28px;
  }
}
@media (max-width: 900px) {
  .kpi-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 720px) {
  .emotion-body {
    padding: 12px 13px 2px;
  }
  .kpi-grid {
    gap: 8px;
  }
  .gauge-grid {
    gap: 22px;
    justify-content: space-around;
    padding-bottom: 4px;
  }
  .seal-dist {
    padding: 10px 13px 14px;
  }
}
</style>
