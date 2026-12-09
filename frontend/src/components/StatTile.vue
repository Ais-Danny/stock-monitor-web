<script setup lang="ts">
withDefaults(
  defineProps<{
    label: string
    value: string | number
    unit?: string
    sub?: string
    tone?: 'up' | 'down' | 'flat' | 'gold' | 'blue' | 'orange' | 'purple' | 'muted'
    size?: 'md' | 'lg'
    accent?: boolean
  }>(),
  { tone: 'muted', size: 'md', accent: false },
)
</script>

<template>
  <div class="stat-tile" :class="[tone, size]">
    <div class="stat-top">
      <span class="stat-label">{{ label }}</span>
      <slot name="icon" />
    </div>
    <div class="stat-value num">
      <slot name="value">{{ value }}<span v-if="unit" class="unit">{{ unit }}</span></slot>
    </div>
    <div class="stat-sub">
      <slot>{{ sub }}</slot>
    </div>
    <i v-if="accent" class="stat-accent" />
  </div>
</template>

<style scoped>
.stat-tile {
  position: relative;
  padding: 13px 15px 12px;
  border-radius: 12px;
  border: 1px solid var(--border);
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.045), rgba(255, 255, 255, 0.012));
  overflow: hidden;
  isolation: isolate;
}
.stat-tile::after {
  content: '';
  position: absolute;
  inset: -40% -20% auto auto;
  width: 110px;
  height: 110px;
  border-radius: 50%;
  background: currentColor;
  opacity: 0.07;
  filter: blur(26px);
  z-index: -1;
}
.stat-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  color: var(--text-3);
  font-size: 11.5px;
  font-weight: 600;
  letter-spacing: 0.4px;
}
.stat-value {
  margin-top: 5px;
  font-size: 24px;
  font-weight: 700;
  line-height: 1.15;
  color: var(--text);
  white-space: nowrap;
}
.stat-value .unit {
  margin-left: 4px;
  font-family: var(--sans);
  font-size: 11.5px;
  font-weight: 600;
  color: var(--text-3);
}
.stat-sub {
  margin-top: 4px;
  color: var(--text-3);
  font-size: 11px;
  min-height: 16px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.stat-accent {
  position: absolute;
  left: 0;
  top: 14px;
  bottom: 14px;
  width: 3px;
  border-radius: 99px;
  background: currentColor;
  box-shadow: 0 0 12px currentColor;
}

.up { color: var(--up); }
.down { color: var(--down); }
.flat { color: var(--flat); }
.gold { color: var(--gold); }
.blue { color: var(--blue); }
.orange { color: var(--orange); }
.purple { color: var(--purple); }
.muted { color: var(--text-2); }

.up .stat-value { color: var(--up); }
.down .stat-value { color: var(--down); }
.gold .stat-value { color: var(--gold); }
.blue .stat-value { color: var(--blue); }
.orange .stat-value { color: var(--orange); }
.purple .stat-value { color: var(--purple); }
.muted .stat-value { color: var(--text); }

.lg {
  padding: 16px 18px;
}
.lg .stat-value {
  font-size: 30px;
}

@media (max-width: 720px) {
  .stat-sub {
    white-space: normal;
    line-height: 1.35;
  }
}
</style>
