<script setup lang="ts">
import { computed, onMounted, watch } from 'vue'
import { RouterView, useRoute } from 'vue-router'
import SideNav from '@/components/SideNav.vue'
import TopBar from '@/components/TopBar.vue'
import StockDetailModal from '@/components/StockDetailModal.vue'
import SearchDialog from '@/components/SearchDialog.vue'
import ToastStack from '@/components/ToastStack.vue'
import { useAuthStore } from '@/stores/auth'
import { useConfigStore } from '@/stores/config'
import { useQuotesStore } from '@/stores/quotes'
import { useSessionStore } from '@/stores/session'
import { useUiStore } from '@/stores/ui'
import { usePolling } from '@/composables/usePolling'
import { effectiveInterval } from '@/utils/market'

const auth = useAuthStore()
const session = useSessionStore()
const config = useConfigStore()
const quotes = useQuotesStore()
const ui = useUiStore()
const route = useRoute()

const plainLayout = computed(() => route.meta.plain === true)
const booting = computed(
  () =>
    !auth.initialized ||
    (!auth.isAuthenticated && route.meta.public !== true) ||
    (auth.isAuthenticated && route.name === 'login') ||
    (auth.isAuthenticated && auth.mustChangePassword && route.name !== 'change-password'),
)

onMounted(async () => {
  await auth.bootstrap()
})

watch(
  () => [auth.user?.id ?? null, auth.mustChangePassword] as const,
  async ([userId, mustChange]) => {
    if (userId !== null && !mustChange && auth.user) {
      try {
        await session.activate(auth.user)
      } catch (e) {
        ui.notify(`加载用户配置失败：${e instanceof Error ? e.message : e}`, 'error')
      }
    } else {
      session.clear()
    }
  },
  { immediate: true },
)

// 只读服务端共享行情缓存，不再由每个客户端驱动上游抓取
usePolling(
  async () => {
    if (!auth.isAuthenticated || auth.mustChangePassword) return
    await quotes.poll()
  },
  () => effectiveInterval(config.intervalMs),
)

watch(
  () => ui.refreshTick,
  () => {
    if (!auth.isAuthenticated || auth.mustChangePassword) return
    quotes.requestPoll(true)
    ui.notify('已请求刷新行情缓存', 'success', 1400)
  },
)

watch(
  () => route.meta.title,
  (title) => {
    document.title = `${title ?? 'A股监控'} · Stock Monitor`
  },
  { immediate: true },
)
</script>

<template>
  <div v-if="booting" class="app-boot">
    <div class="boot-logo">A</div>
    <div class="boot-title">A股监控</div>
    <span class="spinner" />
  </div>

  <div v-else-if="plainLayout" class="plain-app">
    <RouterView />
    <ToastStack />
  </div>

  <div v-else class="app-shell" :class="{ 'sidebar-collapsed': ui.sidebarCollapsed }">
    <SideNav />
    <div class="app-main">
      <TopBar />
      <main class="page">
        <RouterView v-slot="{ Component }">
          <Transition name="page" mode="out-in">
            <component :is="Component" />
          </Transition>
        </RouterView>
      </main>
    </div>

    <StockDetailModal v-if="ui.detail" />
    <SearchDialog v-if="ui.searchOpen" />
    <ToastStack />
  </div>
</template>

<style scoped>
.plain-app {
  min-height: 100vh;
}
.app-boot {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 12px;
  color: var(--text-3);
}
.boot-logo {
  width: 52px;
  height: 52px;
  border-radius: 15px;
  display: grid;
  place-items: center;
  font-family: var(--mono);
  font-size: 27px;
  font-weight: 800;
  color: #07111f;
  background: linear-gradient(135deg, #8ec5ff, #4f9dff 55%, #6f7dfb);
  box-shadow: 0 8px 26px rgba(79, 157, 255, 0.35);
}
.boot-title {
  color: var(--text-2);
  font-size: 13px;
  font-weight: 700;
  letter-spacing: 2px;
}
</style>
