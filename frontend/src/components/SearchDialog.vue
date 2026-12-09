<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import * as api from '@/api/client'
import type { SearchResult } from '@/api/types'
import { useConfigStore } from '@/stores/config'
import { useUiStore } from '@/stores/ui'
import AppIcon from './AppIcon.vue'

const ui = useUiStore()
const config = useConfigStore()

const query = ref('')
const loading = ref(false)
const results = ref<SearchResult[]>([])
const error = ref('')
const added = ref<Set<string>>(new Set())
const inputRef = ref<HTMLInputElement | null>(null)

async function runSearch() {
  const keyword = query.value.trim()
  if (!keyword || loading.value) return
  loading.value = true
  error.value = ''
  try {
    const res = await api.searchStocks(keyword)
    results.value = res.results
    if (!res.results.length) error.value = '未找到匹配的 A 股，试试股票代码'
  } catch (e) {
    error.value = e instanceof Error ? e.message : '搜索失败，请重试'
  } finally {
    loading.value = false
  }
}

async function add(row: SearchResult) {
  try {
    const ok = await config.add(row.prefixed)
    if (ok) {
      added.value = new Set(added.value).add(row.prefixed)
      ui.notify(`已添加 ${row.name} 到自选`, 'success')
    } else {
      ui.notify(`${row.name} 已在自选中`, 'warning')
    }
  } catch (e) {
    ui.notify(`添加失败：${e instanceof Error ? e.message : e}`, 'error')
  }
}

function view(row: SearchResult) {
  ui.openDetail(row.prefixed, row.name)
  ui.closeSearch()
}

function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape') ui.closeSearch()
}

onMounted(() => {
  window.addEventListener('keydown', onKeydown)
  nextTick(() => inputRef.value?.focus())
})
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>

<template>
  <Teleport to="body">
    <div class="modal-overlay" @mousedown.self="ui.closeSearch()">
      <div class="search-dialog">
        <div class="search-head">
          <div class="search-title">
            <AppIcon name="search" :size="17" />
            <strong>搜索股票</strong>
            <span>按名称或代码查找 A 股</span>
          </div>
          <button class="icon-btn" title="关闭" @click="ui.closeSearch()">
            <AppIcon name="close" :size="16" />
          </button>
        </div>

        <div class="search-bar">
          <input
            ref="inputRef"
            v-model="query"
            class="field grow"
            placeholder="例如：贵州茅台 / 600519 / 宁德"
            @keydown.enter="runSearch"
          />
          <button class="btn btn-primary" :disabled="loading" @click="runSearch">
            <span v-if="loading" class="spinner" />
            <AppIcon v-else name="search" :size="15" />
            搜索
          </button>
        </div>

        <div class="search-body">
          <div v-if="error" class="search-hint error">
            <AppIcon name="warning" :size="15" />
            {{ error }}
          </div>
          <div v-else-if="!results.length" class="empty-state">
            <div class="empty-icon">🔎</div>
            <div>输入股票名称或代码，回车搜索</div>
            <div class="muted">搜索结果仅保留沪深 A 股</div>
          </div>

          <div v-else class="result-list">
            <div v-for="row in results" :key="row.prefixed" class="result-row" @dblclick="view(row)">
              <div class="result-main">
                <div class="result-name">
                  <strong>{{ row.name }}</strong>
                  <span class="tag tag-muted">{{ row.market || 'A股' }}</span>
                </div>
                <div class="result-code num">{{ row.prefixed }}</div>
              </div>
              <div class="result-actions">
                <button class="btn btn-sm" @click="view(row)">
                  <AppIcon name="external" :size="13" />
                  详情
                </button>
                <button
                  class="btn btn-sm"
                  :class="added.has(row.prefixed) ? 'btn-ghost' : 'btn-primary'"
                  :disabled="added.has(row.prefixed)"
                  @click="add(row)"
                >
                  <AppIcon :name="added.has(row.prefixed) ? 'check' : 'plus'" :size="13" />
                  {{ added.has(row.prefixed) ? '已添加' : '加自选' }}
                </button>
              </div>
            </div>
          </div>
        </div>

        <div class="search-foot muted">
          数据源：东方财富搜索接口 · 双击结果可直接打开详情
        </div>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.modal-overlay {
  position: fixed;
  inset: 0;
  z-index: 120;
  display: flex;
  align-items: flex-start;
  justify-content: center;
  padding: 10vh 18px 24px;
  background: rgba(3, 6, 11, 0.66);
  backdrop-filter: blur(5px);
  animation: fadeIn 0.16s ease;
}
.search-dialog {
  width: 100%;
  max-width: 580px;
  border-radius: 16px;
  border: 1px solid var(--border-strong);
  background: linear-gradient(180deg, #141c29, #0d131d);
  box-shadow: var(--shadow);
  overflow: hidden;
  animation: slideUp 0.2s ease;
}
.search-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 16px;
  border-bottom: 1px solid var(--border);
}
.search-title {
  display: flex;
  align-items: center;
  gap: 9px;
  color: var(--text-2);
}
.search-title strong {
  color: var(--text);
  font-size: 14.5px;
}
.search-title span {
  color: var(--text-3);
  font-size: 11px;
}
.search-bar {
  display: flex;
  gap: 9px;
  padding: 14px 16px 10px;
}
.search-bar .field {
  height: 38px;
}
.search-body {
  min-height: 260px;
  max-height: 52vh;
  overflow: auto;
  padding: 4px 10px 8px;
}
.search-hint {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 14px;
  font-size: 12.5px;
  color: var(--text-2);
}
.search-hint.error {
  color: var(--orange);
}
.result-list {
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.result-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 10px;
  border-radius: 9px;
  transition: background 0.14s ease;
}
.result-row:hover {
  background: rgba(86, 162, 255, 0.07);
}
.result-main {
  min-width: 0;
}
.result-name {
  display: flex;
  align-items: center;
  gap: 8px;
}
.result-name strong {
  font-size: 13.5px;
}
.result-code {
  margin-top: 2px;
  color: var(--text-3);
  font-size: 11.5px;
}
.result-actions {
  display: flex;
  gap: 6px;
  flex: 0 0 auto;
}
.search-foot {
  padding: 9px 16px;
  border-top: 1px solid var(--border);
  font-size: 10.5px;
}

@keyframes fadeIn {
  from { opacity: 0; }
}
@keyframes slideUp {
  from { opacity: 0; transform: translateY(10px) scale(0.99); }
}

@media (max-width: 480px) {
  .modal-overlay {
    padding: 6vh 10px 16px;
  }
  .search-dialog {
    width: 100%;
  }
  .search-title span {
    display: none;
  }
  .search-body {
    max-height: 58vh;
  }
  .result-row {
    flex-wrap: wrap;
    gap: 8px;
  }
  .result-actions {
    width: 100%;
    justify-content: flex-end;
  }
}
</style>
