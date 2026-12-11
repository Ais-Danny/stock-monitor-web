<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as api from '@/api/client'
import type { WatchlistImportResult } from '@/api/types'
import { useConfigStore } from '@/stores/config'
import { useUiStore } from '@/stores/ui'
import AppIcon from './AppIcon.vue'

const emit = defineEmits<{
  close: []
  imported: [result: WatchlistImportResult]
}>()

const config = useConfigStore()
const ui = useUiStore()

type Tab = 'ths' | 'paste'
const tab = ref<Tab>('ths')
const username = ref('')
const password = ref('')
const syncing = ref(false)
const importing = ref(false)
const error = ref('')
const cachedSession = ref(false)
const thsCodes = ref<string[]>([])
const thsSkipped = ref(0)
const pasteText = ref('')
const mode = ref<'append' | 'replace'>('append')

const IMPORT_RE =
  /(?:^|[^0-9A-Za-z])((?:(sh|sz|bj))?(\d{6})(?:\.(sh|sz|bj|ss))?)(?![0-9A-Za-z])/gi

function toPrefixed(code: string): string {
  if (/^(sh|sz|bj)/.test(code)) return code
  if (/^(0|3|1)/.test(code)) return `sz${code}`
  if (/^(4|8|92)/.test(code)) return `bj${code}`
  return `sh${code}`
}

function parsePaste(text: string): string[] {
  const out: string[] = []
  const re = new RegExp(IMPORT_RE.source, 'gi')
  let match: RegExpExecArray | null
  while ((match = re.exec(text))) {
    const prefix = (match[2] || match[4] || '').toLowerCase()
    const normalizedPrefix = prefix === 'ss' ? 'sh' : prefix
    const code = match[3]
    const prefixed = normalizedPrefix
      ? `${normalizedPrefix}${code}`
      : toPrefixed(code)
    if (!out.includes(prefixed)) out.push(prefixed)
  }
  return out
}

const pasteCodes = computed(() => parsePaste(pasteText.value))
const previewCodes = computed(() =>
  tab.value === 'ths' ? thsCodes.value : pasteCodes.value,
)
const previewSkipped = computed(() => (tab.value === 'ths' ? thsSkipped.value : 0))
const afterCount = computed(() => {
  if (mode.value === 'replace') return previewCodes.value.length
  const existing = new Set(config.stockList)
  return config.stockList.length + previewCodes.value.filter((c) => !existing.has(c)).length
})

function switchTab(next: Tab) {
  tab.value = next
  error.value = ''
}

async function syncThs() {
  if (syncing.value) return
  error.value = ''
  if (Boolean(username.value.trim()) !== Boolean(password.value)) {
    error.value = '请同时填写同花顺账号和密码'
    return
  }
  syncing.value = true
  try {
    const res = await api.syncThsWatchlist({
      username: username.value.trim(),
      password: password.value,
    })
    thsCodes.value = res.codes
    thsSkipped.value = res.skipped
    cachedSession.value = res.cached
    password.value = ''
    ui.notify(`已获取 ${res.count} 只同花顺自选`, 'success')
  } catch (e) {
    thsCodes.value = []
    thsSkipped.value = 0
    error.value = e instanceof Error ? e.message : '获取同花顺自选失败'
  } finally {
    syncing.value = false
  }
}

async function confirmImport() {
  if (importing.value || !previewCodes.value.length) return
  error.value = ''
  importing.value = true
  try {
    const res = await config.importCodes(previewCodes.value, mode.value)
    const parts = [`导入 ${res.imported} 只`]
    if (res.skipped) parts.push(`跳过 ${res.skipped} 只重复`)
    if (res.invalid) parts.push(`忽略 ${res.invalid} 个无效代码`)
    ui.notify(parts.join('，'), 'success')
    emit('imported', res)
    emit('close')
  } catch (e) {
    error.value = e instanceof Error ? e.message : '导入失败'
  } finally {
    importing.value = false
  }
}

function close() {
  if (importing.value) return
  emit('close')
}

function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape') close()
}

watch(tab, () => {
  error.value = ''
})

onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>

<template>
  <Teleport to="body">
    <div class="import-overlay" @mousedown.self="close">
      <section class="import-dialog" role="dialog" aria-modal="true" aria-label="导入自选">
        <header class="import-head">
          <div class="import-title">
            <AppIcon name="upload" :size="17" />
            <strong>导入自选</strong>
            <span>同花顺账号同步 / 粘贴代码</span>
          </div>
          <button class="icon-btn" title="关闭" @click="close">
            <AppIcon name="close" :size="16" />
          </button>
        </header>

        <div class="import-tabs">
          <button :class="{ active: tab === 'ths' }" @click="switchTab('ths')">
            <AppIcon name="refresh" :size="14" />
            同花顺账号
          </button>
          <button :class="{ active: tab === 'paste' }" @click="switchTab('paste')">
            <AppIcon name="download" :size="14" />
            粘贴代码
          </button>
        </div>

        <div class="import-body">
          <template v-if="tab === 'ths'">
            <div class="import-fields">
              <label class="import-field">
                <span>同花顺账号</span>
                <input
                  v-model="username"
                  class="field"
                  autocomplete="username"
                  placeholder="手机号 / 账号"
                />
              </label>
              <label class="import-field">
                <span>同花顺密码</span>
                <input
                  v-model="password"
                  class="field"
                  type="password"
                  autocomplete="current-password"
                  placeholder="仅用于本次登录"
                  @keydown.enter="syncThs"
                />
              </label>
            </div>
            <p class="import-hint">
              密码只用于向同花顺换取登录 Cookie，不会保存在服务器；Cookie 仅在服务端内存缓存
              24 小时。已缓存且服务未重启时，可留空账号密码直接同步。
            </p>
            <button class="btn import-sync" :disabled="syncing" @click="syncThs">
              <span v-if="syncing" class="spinner" />
              <AppIcon v-else name="refresh" :size="14" />
              {{ syncing ? '正在登录同花顺…' : '获取同花顺自选' }}
            </button>
            <p v-if="cachedSession" class="import-note">
              本次使用服务端缓存的同花顺登录状态，未重新输入密码。
            </p>
          </template>

          <template v-else>
            <label class="import-field">
              <span>股票代码</span>
              <textarea
                v-model="pasteText"
                class="field import-textarea"
                placeholder="每行一个代码，例如：&#10;600519&#10;sh600519&#10;000001.SZ&#10;也可直接粘贴同花顺导出的代码列"
              />
            </label>
            <p class="import-hint">
              支持 600519、sh600519、600519.SH、600519.SS，逗号、空格或换行分隔；代码会自动去重。
            </p>
          </template>

          <div v-if="previewCodes.length" class="import-preview">
            <div class="preview-head">
              <strong>识别到 {{ previewCodes.length }} 只股票</strong>
              <span v-if="previewSkipped" class="dim">
                已跳过 {{ previewSkipped }} 个非 A 股/无效标的
              </span>
              <span v-if="tab === 'ths' && cachedSession" class="dim">缓存登录</span>
            </div>
            <div class="code-tags">
              <span v-for="code in previewCodes.slice(0, 24)" :key="code" class="code-tag num">
                {{ code }}
              </span>
              <span v-if="previewCodes.length > 24" class="code-tag more">
                +{{ previewCodes.length - 24 }}
              </span>
            </div>
          </div>
          <div v-else class="empty-state import-empty">
            <div class="empty-icon">📥</div>
            <div>{{ tab === 'ths' ? '登录同花顺后显示自选预览' : '粘贴代码后显示预览' }}</div>
          </div>

          <div class="import-mode">
            <span class="mode-label">导入方式</span>
            <label class="mode-option" :class="{ active: mode === 'append' }">
              <input v-model="mode" type="radio" value="append" />
              <span>
                <b>追加到现有自选</b>
                <small>保留当前 {{ config.stockList.length }} 只，新增不重复的</small>
              </span>
            </label>
            <label class="mode-option" :class="{ active: mode === 'replace' }">
              <input v-model="mode" type="radio" value="replace" />
              <span>
                <b>覆盖现有自选</b>
                <small>用导入列表替换当前 {{ config.stockList.length }} 只</small>
              </span>
            </label>
          </div>

          <div v-if="error" class="import-error">
            <AppIcon name="warning" :size="14" />
            {{ error }}
          </div>
        </div>

        <footer class="import-actions">
          <span class="import-summary">
            当前 {{ config.stockList.length }} 只，导入后约 {{ afterCount }} 只
          </span>
          <button class="btn" :disabled="importing" @click="close">取消</button>
          <button
            class="btn btn-primary"
            :disabled="importing || !previewCodes.length"
            @click="confirmImport"
          >
            <span v-if="importing" class="spinner" />
            确认导入
          </button>
        </footer>
      </section>
    </div>
  </Teleport>
</template>

<style scoped>
.import-overlay {
  position: fixed;
  inset: 0;
  z-index: 130;
  display: flex;
  align-items: flex-start;
  justify-content: center;
  padding: 7vh 16px 24px;
  background: rgba(3, 6, 11, 0.68);
  backdrop-filter: blur(5px);
  animation: fadeIn 0.16s ease;
}
.import-dialog {
  width: 100%;
  max-width: 640px;
  max-height: 86vh;
  display: flex;
  flex-direction: column;
  border-radius: 16px;
  border: 1px solid var(--border-strong);
  background: linear-gradient(180deg, #141c29, #0d131d);
  box-shadow: var(--shadow);
  overflow: hidden;
  animation: slideUp 0.2s ease;
}
.import-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 16px;
  border-bottom: 1px solid var(--border);
}
.import-title {
  display: flex;
  align-items: center;
  gap: 9px;
  color: var(--text-2);
  flex-wrap: wrap;
}
.import-title strong {
  color: var(--text);
  font-size: 14.5px;
}
.import-title span {
  color: var(--text-3);
  font-size: 11px;
}
.import-tabs {
  display: flex;
  gap: 6px;
  padding: 10px 16px 0;
  border-bottom: 1px solid var(--border);
}
.import-tabs button {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 8px 13px;
  border: 1px solid transparent;
  border-bottom: none;
  border-radius: 9px 9px 0 0;
  background: transparent;
  color: var(--text-3);
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.15s ease;
}
.import-tabs button:hover {
  color: var(--text-2);
}
.import-tabs button.active {
  color: var(--blue);
  background: var(--blue-soft);
  border-color: var(--border);
}
.import-body {
  padding: 14px 16px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.import-fields {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}
.import-field {
  display: flex;
  flex-direction: column;
  gap: 5px;
  color: var(--text-2);
  font-size: 11.5px;
  font-weight: 600;
}
.import-field .field {
  height: 38px;
}
.import-textarea {
  height: auto;
  min-height: 140px;
  padding: 9px 10px;
  resize: vertical;
  font-family: var(--mono);
  font-size: 12px;
  line-height: 1.6;
}
.import-hint {
  margin: 0;
  color: var(--text-3);
  font-size: 10.5px;
  line-height: 1.6;
}
.import-sync {
  align-self: flex-start;
}
.import-note {
  margin: 0;
  color: var(--down);
  font-size: 10.5px;
}
.import-preview {
  border: 1px solid var(--border);
  border-radius: 10px;
  background: rgba(255, 255, 255, 0.02);
  padding: 10px 12px;
}
.preview-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  font-size: 11.5px;
  color: var(--text-2);
}
.preview-head strong {
  color: var(--text);
  font-size: 12px;
}
.code-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  margin-top: 8px;
  max-height: 92px;
  overflow: auto;
}
.code-tag {
  padding: 2px 7px;
  border-radius: 5px;
  background: rgba(86, 162, 255, 0.1);
  border: 1px solid rgba(86, 162, 255, 0.18);
  color: var(--blue);
  font-size: 10.5px;
}
.code-tag.more {
  color: var(--text-3);
  background: rgba(255, 255, 255, 0.04);
  border-color: var(--border);
}
.import-empty {
  padding: 18px 10px;
}
.import-empty .empty-icon {
  font-size: 22px;
}
.import-mode {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
  align-items: stretch;
}
.mode-label {
  grid-column: 1 / -1;
  color: var(--text-2);
  font-size: 11.5px;
  font-weight: 600;
}
.mode-option {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 9px 10px;
  border: 1px solid var(--border);
  border-radius: 9px;
  background: rgba(255, 255, 255, 0.02);
  cursor: pointer;
  transition: border-color 0.15s ease, background 0.15s ease;
}
.mode-option.active {
  border-color: var(--blue);
  background: var(--blue-soft);
}
.mode-option input {
  margin-top: 2px;
  accent-color: var(--blue);
}
.mode-option span {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}
.mode-option b {
  color: var(--text);
  font-size: 11.5px;
}
.mode-option small {
  color: var(--text-3);
  font-size: 10px;
  line-height: 1.4;
}
.import-error {
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 8px 10px;
  border-radius: 8px;
  border: 1px solid rgba(255, 77, 94, 0.24);
  background: var(--up-soft);
  color: var(--up);
  font-size: 11.5px;
}
.import-actions {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 12px 16px;
  border-top: 1px solid var(--border);
}
.import-summary {
  margin-right: auto;
  color: var(--text-3);
  font-size: 10.5px;
}
@media (max-width: 560px) {
  .import-overlay {
    padding: 0;
  }
  .import-dialog {
    width: 100vw;
    height: 100vh;
    max-height: none;
    border-radius: 0;
  }
  .import-fields,
  .import-mode {
    grid-template-columns: 1fr;
  }
  .import-actions {
    flex-wrap: wrap;
  }
  .import-summary {
    flex-basis: 100%;
  }
}
@keyframes fadeIn {
  from {
    opacity: 0;
  }
}
@keyframes slideUp {
  from {
    opacity: 0;
    transform: translateY(10px) scale(0.99);
  }
}
</style>
