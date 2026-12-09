<script setup lang="ts">
import type { Trade } from '@/api/types'
import { fmtAmount, fmtPrice } from '@/utils/format'

defineProps<{
  trades: Trade[]
  prevClose: number
}>()

function sideTone(side: Trade['side']): string {
  if (side === 'B') return 'up'
  if (side === 'S') return 'down'
  return 'flat'
}

function sideLabel(side: Trade['side']): string {
  if (side === 'B') return '买'
  if (side === 'S') return '卖'
  return '中'
}
</script>

<template>
  <section class="trades">
    <div class="trades-head">
      <span>最近成交</span>
      <span class="muted">红买 · 绿卖 · ★ 百万大单</span>
    </div>

    <div v-if="!trades.length" class="empty-state" style="padding: 26px 10px">
      <div class="empty-icon">🧾</div>
      <div>暂无成交数据</div>
      <div class="muted">盘前 / 停牌或请求暂未返回</div>
    </div>

    <div v-else class="trade-list">
      <div v-for="(trade, index) in trades.slice(0, 10)" :key="`${trade.time}-${index}`" class="trade-row">
        <span class="trade-time num">{{ trade.time.slice(0, 8) }}</span>
        <span class="trade-side" :class="sideTone(trade.side)">{{ sideLabel(trade.side) }}</span>
        <span class="trade-price num" :class="sideTone(trade.side)">
          {{ fmtPrice(trade.price) }}
        </span>
        <span class="trade-amount num" :class="trade.amount >= 1e6 ? 'gold' : 'dim'">
          <template v-if="trade.amount >= 1e6">★</template>{{ fmtAmount(trade.amount) }}
        </span>
      </div>
    </div>
  </section>
</template>

<style scoped>
.trades {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  border: 1px solid var(--border);
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.02);
  overflow: hidden;
}
.trades-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 10px 12px;
  border-bottom: 1px solid var(--border);
  font-size: 12px;
  font-weight: 700;
  color: var(--text-2);
}
.trades-head .muted {
  font-size: 9.5px;
  font-weight: 500;
}
.trade-list {
  padding: 4px 6px 6px;
  overflow: auto;
}
.trade-row {
  display: grid;
  grid-template-columns: 58px 18px minmax(0, 1fr) 66px;
  align-items: center;
  gap: 4px;
  height: 24px;
  padding: 0 6px;
  border-radius: 5px;
  font-size: 11px;
}
.trade-row:nth-child(odd) {
  background: rgba(255, 255, 255, 0.02);
}
.trade-time {
  color: var(--text-3);
  font-size: 10px;
}
.trade-side {
  font-size: 9.5px;
  font-weight: 700;
  text-align: center;
}
.trade-price {
  text-align: right;
  font-weight: 600;
  font-size: 11.5px;
}
.trade-amount {
  text-align: right;
  font-size: 10.5px;
}
</style>
