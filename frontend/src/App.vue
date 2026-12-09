<script setup lang="ts">
import { nextTick, onMounted, watch } from 'vue'
import { RouterView, useRoute } from 'vue-router'
import SideNav from '@/components/SideNav.vue'
import TopBar from '@/components/TopBar.vue'
import StockDetailModal from '@/components/StockDetailModal.vue'
import SearchDialog from '@/components/SearchDialog.vue'
import ToastStack from '@/components/ToastStack.vue'
import { useConfigStore } from '@/stores/config'
import { useQuotesStore } from '@/stores/quotes'
import { useUiStore } from '@/stores/ui'
import { usePolling } from '@/composables/usePolling'
import { effectiveInterval } from '@/utils/market'

const config = useConfigStore()
const quotes = useQuotesStore()
const ui = useUiStore()
const route = useRoute()

onMounted(async () => {
  try {
    await config.load()
    // 等各视图把自选代码注册进行情总线后，立即拉一轮，避免首个轮询落空
    await nextTick()
    await quotes.poll()
  } catch (e) {
    ui.notify(`配置加载失败：${e instanceof Error ? e.message : e}`, 'error')
  }
})

// 全局唯一的行情轮询（Web 版 QuoteHub）：各视图只注册需求代码
usePolling(
  () => quotes.poll(),
  () => effectiveInterval(config.intervalMs),
)

watch(
  () => ui.refreshTick,
  async () => {
    await quotes.poll()
    ui.notify('行情已刷新', 'success', 1400)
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
  <div class="app-shell" :class="{ 'sidebar-collapsed': ui.sidebarCollapsed }">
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
