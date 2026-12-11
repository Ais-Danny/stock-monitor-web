<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import AppIcon from './AppIcon.vue'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'

const route = useRoute()
const ui = useUiStore()
const auth = useAuthStore()

const items = computed(() => {
  const base = [
    { path: '/watchlist', label: '自选行情', icon: 'star' },
    { path: '/ladder', label: '连板梯队', icon: 'layers' },
    { path: '/auction', label: '昨日竞价', icon: 'clock' },
    { path: '/history', label: '历史复盘', icon: 'archive' },
    { path: '/emotion', label: '情绪周期', icon: 'activity' },
    { path: '/ranking', label: '市场异动', icon: 'zap' },
  ]
  if (auth.isAdmin) {
    base.push({ path: '/admin/users', label: '用户管理', icon: 'users' })
  }
  return base
})
</script>

<template>
  <aside class="sidebar">
    <div class="brand">
      <div class="logo">A</div>
      <div class="brand-text">
        <strong>A股监控</strong>
        <span>Stock Monitor</span>
      </div>
    </div>

    <button class="collapse-btn" :title="ui.sidebarCollapsed ? '展开侧栏' : '收起侧栏'" @click="ui.toggleSidebar()">
      <AppIcon name="menu" :size="17" />
    </button>

    <nav class="nav">
      <RouterLink
        v-for="item in items"
        :key="item.path"
        :to="item.path"
        class="nav-item"
        active-class="active"
        :title="item.label"
      >
        <AppIcon :name="item.icon" :size="19" />
        <span class="nav-label">{{ item.label }}</span>
        <i class="nav-glow" />
      </RouterLink>
    </nav>

    <div class="sidebar-foot">
      <div class="source">
        <i class="dot" />
        <span>腾讯 · 东方财富</span>
      </div>
      <div class="ver">Web v1.0 · {{ route.path.slice(1) || 'watchlist' }}</div>
    </div>
  </aside>
</template>

<style scoped>
.sidebar {
  position: sticky;
  top: 0;
  height: 100vh;
  display: flex;
  flex-direction: column;
  padding: 18px 12px 16px;
  border-right: 1px solid var(--border);
  background: linear-gradient(180deg, rgba(14, 20, 30, 0.96), rgba(8, 12, 18, 0.96));
  backdrop-filter: blur(16px);
  z-index: 40;
  overflow: hidden;
}

.brand {
  display: flex;
  align-items: center;
  gap: 11px;
  padding: 2px 8px 18px;
  min-height: 46px;
}
.logo {
  width: 36px;
  height: 36px;
  flex: 0 0 36px;
  border-radius: 11px;
  display: grid;
  place-items: center;
  font-family: var(--mono);
  font-weight: 800;
  font-size: 19px;
  color: #07111f;
  background: linear-gradient(135deg, #8ec5ff, #4f9dff 55%, #6f7dfb);
  box-shadow: 0 6px 20px rgba(79, 157, 255, 0.35);
}
.brand-text {
  display: flex;
  flex-direction: column;
  line-height: 1.15;
  white-space: nowrap;
}
.brand-text strong {
  font-size: 15.5px;
  letter-spacing: 0.5px;
}
.brand-text span {
  font-size: 10px;
  color: var(--text-3);
  letter-spacing: 1.6px;
  text-transform: uppercase;
  margin-top: 3px;
}

.collapse-btn {
  position: absolute;
  right: 10px;
  top: 22px;
  width: 26px;
  height: 26px;
  display: grid;
  place-items: center;
  border-radius: 7px;
  border: 1px solid transparent;
  background: transparent;
  color: var(--text-3);
  opacity: 0;
  transition: all 0.16s ease;
}
.sidebar:hover .collapse-btn {
  opacity: 1;
}
.collapse-btn:hover {
  color: var(--text);
  background: rgba(255, 255, 255, 0.06);
}

.nav {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin-top: 4px;
}
.nav-item {
  position: relative;
  display: flex;
  align-items: center;
  gap: 12px;
  height: 42px;
  padding: 0 12px;
  border-radius: 10px;
  color: var(--text-2);
  font-size: 13.5px;
  font-weight: 600;
  transition: color 0.16s ease, background 0.16s ease;
  white-space: nowrap;
  overflow: hidden;
}
.nav-item:hover {
  color: var(--text);
  background: rgba(255, 255, 255, 0.045);
}
.nav-item.active {
  color: #dcebff;
  background: linear-gradient(90deg, rgba(79, 157, 255, 0.2), rgba(79, 157, 255, 0.06));
}
.nav-item.active::before {
  content: '';
  position: absolute;
  left: 0;
  top: 10px;
  bottom: 10px;
  width: 3px;
  border-radius: 99px;
  background: var(--blue);
  box-shadow: 0 0 12px var(--blue);
}
.nav-glow {
  position: absolute;
  right: -30px;
  width: 40px;
  height: 40px;
  border-radius: 50%;
  background: rgba(79, 157, 255, 0.35);
  filter: blur(18px);
  opacity: 0;
  transition: opacity 0.2s ease;
}
.nav-item.active .nav-glow {
  opacity: 0.7;
}

.sidebar-foot {
  margin-top: auto;
  padding: 12px 10px 2px;
  border-top: 1px solid var(--border);
  color: var(--text-3);
  font-size: 10.5px;
  line-height: 1.7;
  white-space: nowrap;
  overflow: hidden;
}
.source {
  display: flex;
  align-items: center;
  gap: 7px;
}
.source .dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--down);
  box-shadow: 0 0 8px var(--down);
}
.ver {
  font-family: var(--mono);
  opacity: 0.7;
  margin-top: 2px;
}

/* 收起态 */
.app-shell.sidebar-collapsed .sidebar {
  padding-left: 10px;
  padding-right: 10px;
}
.app-shell.sidebar-collapsed .brand {
  justify-content: center;
  padding-left: 0;
  padding-right: 0;
}
.app-shell.sidebar-collapsed .brand-text,
.app-shell.sidebar-collapsed .nav-label,
.app-shell.sidebar-collapsed .sidebar-foot,
.app-shell.sidebar-collapsed .collapse-btn {
  display: none;
}
.app-shell.sidebar-collapsed .nav-item {
  justify-content: center;
  padding: 0;
}

@media (max-width: 860px) {
  .brand-text,
  .nav-label,
  .sidebar-foot {
    display: none;
  }
  .brand {
    justify-content: center;
    padding-left: 0;
    padding-right: 0;
  }
  .nav-item {
    justify-content: center;
    padding: 0;
  }
  .collapse-btn {
    display: none;
  }
}
</style>
