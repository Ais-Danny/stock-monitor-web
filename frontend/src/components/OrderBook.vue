<script setup lang="ts">
import { computed } from 'vue'
import type { Quote } from '@/api/types'
import { fmtAmount, fmtHands } from '@/utils/format'

const props = defineProps<{ quote: Quote | null }>()

const ASK_LABELS = ['卖五', '卖四', '卖三', '卖二', '卖一']
const BID_LABELS = ['买一', '买二', '买三', '买四', '买五']

const hasBook = computed(() => {
  const q = props.quote
  if (!q) return false
  const levels = [...q.bids, ...q.asks]
  return levels.some((level) => level.price > 0) || q.bid1 > 0
})

const maxAmount = computed(() => {
  const q = props.quote
  if (!q) return 1
  const values = [...q.bids, ...q.asks].map((level) => level.amount)
  return Math.max(1, ...values)
})

const asks = computed(() => {
  const q = props.quote
  if (!q) return []
  return [...q.asks].reverse().map((level, index) => ({
    label: ASK_LABELS[index] ?? '',
    ...level,
  }))
})

const bids = computed(() => {
  const q = props.quote
  if (!q) return []
  return q.bids.map((level, index) => ({
    label: BID_LABELS[index] ?? '',
    ...level,
  }))
})

const weibi = computed(() => {
  const q = props.quote
  if (!q) return 0
  const bidVol = q.bids.reduce((sum, level) => sum + (level.price > 0 ? level.volume : 0), 0)
  const askVol = q.asks.reduce((sum, level) => sum + (level.price > 0 ? level.volume : 0), 0)
  if (bidVol + askVol <= 0) return 0
  return ((bidVol - askVol) / (bidVol + askVol)) * 100
})

const sealAmount = computed(() => {
  const q = props.quote
  if (!q) return 0
  const allAsksEmpty = q.asks.every((level) => level.price <= 0)
  if (allAsksEmpty && q.bids[0]?.price > 0) {
    return q.bids[0].price * q.bids[0].volume
  }
  return 0
})

const prevClose = computed(() => props.quote?.prev_close ?? 0)

function priceClass(price: number): string {
  if (!price || !prevClose.value) return 'flat'
  if (price > prevClose.value) return 'up'
  if (price < prevClose.value) return 'down'
  return 'flat'
}

function barWidth(amount: number): string {
  return `${Math.min(100, (amount / maxAmount.value) * 100)}%`
}
</script>

<template>
  <section class="orderbook">
    <div class="ob-head">
      <span>五档盘口</span>
      <span class="ob-meta num" :class="weibi >= 0 ? 'up' : 'down'">委比 {{ weibi >= 0 ? '+' : '' }}{{ weibi.toFixed(1) }}%</span>
    </div>

    <div v-if="!hasBook" class="empty-state" style="padding: 26px 10px">
      <div class="empty-icon">📊</div>
      <div>暂无盘口数据</div>
      <div class="muted small">指数 / 停牌或该标的不提供五档</div>
    </div>

    <div v-else class="levels">
      <div
        v-for="level in asks"
        :key="`a-${level.label}`"
        class="level-row"
        :class="{ empty: level.price <= 0 }"
      >
        <i class="depth ask" :class="level.price > 0 ? 'active' : ''" :style="{ width: barWidth(level.amount) }" />
        <span class="side-label">{{ level.label }}</span>
        <span class="level-price num" :class="priceClass(level.price)">
          {{ level.price > 0 ? level.price.toFixed(2) : '—' }}
        </span>
        <span class="level-volume num">{{ level.price > 0 ? fmtHands(level.volume / 100) : '—' }}</span>
        <span class="level-amount num">{{ level.price > 0 ? fmtAmount(level.amount) : '—' }}</span>
      </div>

      <div class="ob-sep" :class="sealAmount > 0 ? 'gold' : weibi >= 0 ? 'up' : 'down'">
        <template v-if="sealAmount > 0">── 封单 {{ fmtAmount(sealAmount) }} ──</template>
        <template v-else>── 委比 {{ weibi >= 0 ? '+' : '' }}{{ weibi.toFixed(1) }}% ──</template>
      </div>

      <div
        v-for="level in bids"
        :key="`b-${level.label}`"
        class="level-row"
        :class="{ empty: level.price <= 0 }"
      >
        <i class="depth bid" :class="level.price > 0 ? 'active' : ''" :style="{ width: barWidth(level.amount) }" />
        <span class="side-label">{{ level.label }}</span>
        <span class="level-price num" :class="priceClass(level.price)">
          {{ level.price > 0 ? level.price.toFixed(2) : '—' }}
        </span>
        <span class="level-volume num">{{ level.price > 0 ? fmtHands(level.volume / 100) : '—' }}</span>
        <span class="level-amount num">{{ level.price > 0 ? fmtAmount(level.amount) : '—' }}</span>
      </div>
    </div>
  </section>
</template>

<style scoped>
.orderbook {
  border: 1px solid var(--border);
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.02);
  overflow: hidden;
  flex: 0 0 auto;
}
.ob-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 12px;
  border-bottom: 1px solid var(--border);
  font-size: 12px;
  font-weight: 700;
  color: var(--text-2);
}
.ob-meta {
  font-size: 11px;
}
.levels {
  padding: 5px 0;
}
.level-row {
  position: relative;
  display: grid;
  grid-template-columns: 38px minmax(0, 1fr) 52px 54px;
  align-items: center;
  gap: 4px;
  height: 25px;
  padding: 0 10px;
  overflow: hidden;
}
.level-row.empty {
  opacity: 0.45;
}
.depth {
  position: absolute;
  right: 0;
  top: 1px;
  bottom: 1px;
  border-radius: 3px 0 0 3px;
  pointer-events: none;
  transition: width 0.3s ease;
}
.depth.ask.active {
  background: linear-gradient(90deg, rgba(24, 201, 138, 0.02), rgba(24, 201, 138, 0.16));
}
.depth.bid.active {
  background: linear-gradient(90deg, rgba(255, 77, 94, 0.02), rgba(255, 77, 94, 0.16));
}
.side-label {
  position: relative;
  z-index: 1;
  color: var(--text-3);
  font-size: 10.5px;
}
.level-price {
  position: relative;
  z-index: 1;
  text-align: right;
  font-size: 12px;
  font-weight: 600;
}
.level-volume {
  position: relative;
  z-index: 1;
  text-align: right;
  font-size: 10.5px;
  color: var(--text-3);
}
.level-amount {
  position: relative;
  z-index: 1;
  text-align: right;
  font-size: 10.5px;
  color: var(--text-3);
}
.ob-sep {
  margin: 4px 10px;
  padding: 3px 0;
  text-align: center;
  font-family: var(--mono);
  font-size: 10.5px;
  border-top: 1px dashed rgba(132, 152, 184, 0.18);
  border-bottom: 1px dashed rgba(132, 152, 184, 0.18);
}
.ob-sep.gold { color: var(--gold); }
.ob-sep.up { color: var(--up); }
.ob-sep.down { color: var(--down); }
.small {
  font-size: 10.5px;
}
</style>
