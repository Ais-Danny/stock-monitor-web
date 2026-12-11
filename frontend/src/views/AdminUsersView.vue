<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import * as api from '@/api/client'
import type { AdminUser } from '@/api/types'
import AppIcon from '@/components/AppIcon.vue'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import { fmtDateTime } from '@/utils/format'

const auth = useAuthStore()
const ui = useUiStore()

const users = ref<AdminUser[]>([])
const loading = ref(false)
const error = ref('')

const showCreate = ref(false)
const creating = ref(false)
const createError = ref('')
const form = reactive({
  username: '',
  display_name: '',
  password: '',
  is_admin: false,
  force_change: true,
})

const resetTarget = ref<AdminUser | null>(null)
const resetValue = ref('')
const resetting = ref(false)
const resetError = ref('')

const adminCount = computed(() => users.value.filter((u) => u.is_admin && u.is_active).length)

function fmtAccountTime(raw: string | null): string {
  if (!raw) return '—'
  const value = /Z$|[+-]\d{2}:\d{2}$/.test(raw) ? raw : `${raw}Z`
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? raw : fmtDateTime(date)
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const res = await api.listUsers()
    users.value = res.users
  } catch (e) {
    error.value = e instanceof Error ? e.message : '用户列表加载失败'
  } finally {
    loading.value = false
  }
}

function openCreate() {
  form.username = ''
  form.display_name = ''
  form.password = ''
  form.is_admin = false
  form.force_change = true
  createError.value = ''
  showCreate.value = true
}

async function submitCreate() {
  if (creating.value) return
  createError.value = ''
  if (!form.username.trim()) {
    createError.value = '请输入用户名'
    return
  }
  if (form.password.length < 8) {
    createError.value = '初始密码至少需要 8 位'
    return
  }
  creating.value = true
  try {
    await api.createUser({
      username: form.username.trim(),
      display_name: form.display_name.trim(),
      password: form.password,
      is_admin: form.is_admin,
      force_change: form.force_change,
    })
    ui.notify(`用户 ${form.username.trim()} 已创建`, 'success')
    showCreate.value = false
    await load()
  } catch (e) {
    createError.value = e instanceof Error ? e.message : '创建失败'
  } finally {
    creating.value = false
  }
}

async function toggleActive(user: AdminUser) {
  if (user.id === auth.user?.id) return
  const next = !user.is_active
  if (!next && !window.confirm(`确认禁用用户 ${user.username}？该用户会立即退出登录。`)) {
    return
  }
  try {
    await api.updateUser(user.id, { is_active: next })
    ui.notify(`${user.username} 已${next ? '启用' : '禁用'}`, 'success')
    await load()
  } catch (e) {
    ui.notify(e instanceof Error ? e.message : '操作失败', 'error')
  }
}

function canDemote(user: AdminUser): boolean {
  if (user.id === auth.user?.id) return false
  if (!user.is_admin) return false
  return !(user.is_active && adminCount.value <= 1)
}

async function setRole(user: AdminUser, isAdmin: boolean) {
  if (user.is_admin === isAdmin || user.id === auth.user?.id) return
  if (
    !isAdmin &&
    !window.confirm(`确认将 ${user.username} 降为普通用户？该账号将失去用户管理权限。`)
  ) {
    return
  }
  try {
    await api.updateUser(user.id, { is_admin: isAdmin })
    ui.notify(`${user.username} 已${isAdmin ? '设为管理员' : '降为普通用户'}`, 'success')
    await load()
  } catch (e) {
    ui.notify(e instanceof Error ? e.message : '角色调整失败', 'error')
  }
}

function openReset(user: AdminUser) {
  resetTarget.value = user
  resetValue.value = ''
  resetError.value = ''
}

async function submitReset() {
  if (!resetTarget.value || resetting.value) return
  resetError.value = ''
  if (resetValue.value.length < 8) {
    resetError.value = '新密码至少需要 8 位'
    return
  }
  resetting.value = true
  try {
    await api.resetPassword(resetTarget.value.id, resetValue.value)
    ui.notify(`已重置 ${resetTarget.value.username} 的密码`, 'success')
    resetTarget.value = null
    await load()
  } catch (e) {
    resetError.value = e instanceof Error ? e.message : '重置失败'
  } finally {
    resetting.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="admin-users">
    <section class="panel head-panel">
      <div class="row wrap grow">
        <h2 class="page-title">用户管理</h2>
        <span class="pill tone-gold"><i class="live-dot" />管理员 {{ adminCount }}</span>
        <span class="muted small">账号由管理员创建，普通用户不开放注册</span>
      </div>
      <div class="toolbar">
        <button class="btn btn-sm" :disabled="loading" @click="load">
          <AppIcon name="refresh" :size="14" :class="{ spin: loading }" />
          刷新
        </button>
        <button class="btn btn-sm btn-primary" @click="openCreate">
          <AppIcon name="plus" :size="14" />
          新增用户
        </button>
      </div>
    </section>

    <section class="panel">
      <div class="panel-head">
        <div class="panel-title">
          <i class="dot" />
          用户列表
          <span class="panel-sub">{{ users.length }} 个账号</span>
        </div>
      </div>

      <div v-if="loading && !users.length" class="loading-block">
        <div v-for="i in 5" :key="i" class="skeleton" style="height: 38px; margin-bottom: 8px" />
      </div>
      <div v-else-if="error" class="empty-state">
        <div class="empty-icon">⚠️</div>
        <div>{{ error }}</div>
        <button class="btn btn-sm" @click="load">重试</button>
      </div>
      <div v-else class="table-wrap">
        <table class="data-table users-table">
          <thead>
            <tr>
              <th class="left">用户名</th>
              <th class="left">显示名</th>
              <th class="left">角色</th>
              <th class="left">状态</th>
              <th>自选数量</th>
              <th>最后登录</th>
              <th class="left">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="user in users" :key="user.id">
              <td class="left">
                <span class="username num">{{ user.username }}</span>
                <span v-if="user.id === auth.user?.id" class="tag tag-blue self-tag">我</span>
              </td>
              <td class="left dim">{{ user.display_name || '—' }}</td>
              <td class="left">
                <span class="tag" :class="user.is_admin ? 'tag-gold' : 'tag-muted'">
                  {{ user.is_admin ? '管理员' : '普通用户' }}
                </span>
              </td>
              <td class="left">
                <span class="tag" :class="user.is_active ? 'tag-down' : 'tag-orange'">
                  {{ user.is_active ? '启用' : '禁用' }}
                </span>
                <span v-if="user.must_change_password" class="tag tag-orange must-tag">待改密</span>
              </td>
              <td class="num dim">{{ user.watchlist_count }}</td>
              <td class="num dim">{{ fmtAccountTime(user.last_login_at) }}</td>
              <td class="left">
                <div class="action-row">
                  <button
                    v-if="user.is_admin"
                    class="btn btn-sm"
                    :disabled="!canDemote(user)"
                    :title="
                      user.id === auth.user?.id
                        ? '不能取消自己的管理员权限'
                        : user.is_active && adminCount <= 1
                          ? '不能降级最后一个管理员'
                          : ''
                    "
                    @click="setRole(user, false)"
                  >
                    设为普通用户
                  </button>
                  <button v-else class="btn btn-sm" @click="setRole(user, true)">
                    设为管理员
                  </button>
                  <button
                    class="btn btn-sm"
                    :disabled="user.id === auth.user?.id"
                    @click="toggleActive(user)"
                  >
                    {{ user.is_active ? '禁用' : '启用' }}
                  </button>
                  <button
                    class="btn btn-sm"
                    :disabled="user.id === auth.user?.id"
                    @click="openReset(user)"
                  >
                    <AppIcon name="key" :size="12" />
                    重置密码
                  </button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
        <div v-if="!users.length" class="empty-state">
          <div class="empty-icon">👥</div>
          <div>暂无用户</div>
        </div>
      </div>
    </section>

    <Teleport to="body">
      <div v-if="showCreate" class="modal-overlay" @mousedown.self="showCreate = false">
        <section class="dialog">
          <div class="dialog-head">
            <div class="panel-title"><i class="dot" />新增用户</div>
            <button class="icon-btn" @click="showCreate = false"><AppIcon name="close" :size="16" /></button>
          </div>
          <form class="dialog-body" @submit.prevent="submitCreate">
            <label class="form-field">
              <span>用户名</span>
              <input v-model="form.username" class="field" autocomplete="off" placeholder="3-32 位字母 / 数字 / _ -" />
            </label>
            <label class="form-field">
              <span>显示名</span>
              <input v-model="form.display_name" class="field" autocomplete="off" placeholder="可选" />
            </label>
            <label class="form-field">
              <span>初始密码</span>
              <input v-model="form.password" class="field" type="password" autocomplete="new-password" placeholder="至少 8 位" />
            </label>
            <div class="form-field">
              <span>角色</span>
              <div class="role-options">
                <label class="role-option" :class="{ active: !form.is_admin }">
                  <input v-model="form.is_admin" type="radio" :value="false" />
                  <span class="role-copy">
                    <b>普通用户</b>
                    <small>只能管理自己的自选</small>
                  </span>
                </label>
                <label class="role-option" :class="{ active: form.is_admin }">
                  <input v-model="form.is_admin" type="radio" :value="true" />
                  <span class="role-copy">
                    <b>管理员</b>
                    <small>可创建账号、管理用户</small>
                  </span>
                </label>
              </div>
            </div>
            <div class="check-row">
              <label class="check">
                <input v-model="form.force_change" type="checkbox" />
                要求首次登录改密
              </label>
            </div>
            <p class="hint">新用户默认只有 1 只自选（贵州茅台），登录后可自行添加。</p>
            <div v-if="createError" class="dialog-error">{{ createError }}</div>
            <div class="dialog-actions">
              <button class="btn" type="button" @click="showCreate = false">取消</button>
              <button class="btn btn-primary" type="submit" :disabled="creating">
                <span v-if="creating" class="spinner" />
                创建用户
              </button>
            </div>
          </form>
        </section>
      </div>

      <div v-if="resetTarget" class="modal-overlay" @mousedown.self="resetTarget = null">
        <section class="dialog small">
          <div class="dialog-head">
            <div class="panel-title"><i class="dot" />重置密码 · {{ resetTarget.username }}</div>
            <button class="icon-btn" @click="resetTarget = null"><AppIcon name="close" :size="16" /></button>
          </div>
          <form class="dialog-body" @submit.prevent="submitReset">
            <label class="form-field">
              <span>新密码</span>
              <input v-model="resetValue" class="field" type="password" autocomplete="new-password" placeholder="至少 8 位" />
            </label>
            <p class="hint">重置后该用户所有会话失效，下次登录必须修改密码。</p>
            <div v-if="resetError" class="dialog-error">{{ resetError }}</div>
            <div class="dialog-actions">
              <button class="btn" type="button" @click="resetTarget = null">取消</button>
              <button class="btn btn-primary" type="submit" :disabled="resetting">重置密码</button>
            </div>
          </form>
        </section>
      </div>
    </Teleport>
  </div>
</template>

<style scoped>
.admin-users {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.head-panel {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 13px 18px;
  flex-wrap: wrap;
}
.page-title {
  margin: 0;
  font-size: 18px;
}
.small {
  font-size: 11px;
}
.users-table {
  min-width: 860px;
}
.username {
  font-size: 12.5px;
  font-weight: 600;
}
.self-tag,
.must-tag {
  margin-left: 6px;
}
.action-row {
  display: flex;
  gap: 6px;
}
.loading-block {
  padding: 16px;
}
.dialog {
  width: min(440px, 94vw);
  border-radius: 16px;
  border: 1px solid var(--border-strong);
  background: linear-gradient(180deg, #151e2c, #0d131d);
  box-shadow: var(--shadow);
  overflow: hidden;
}
.dialog.small {
  width: min(380px, 94vw);
}
.dialog-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 16px;
  border-bottom: 1px solid var(--border);
}
.dialog-body {
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 13px;
}
.form-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.form-field > span {
  color: var(--text-2);
  font-size: 11.5px;
  font-weight: 600;
}
.form-field .field {
  height: 38px;
}
.check-row {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
}
.check {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--text-2);
  font-size: 12px;
}
.check input {
  accent-color: var(--blue);
}
.role-options {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}
.role-option {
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
.role-option.active {
  border-color: var(--blue);
  background: var(--blue-soft);
}
.role-option input {
  margin-top: 2px;
  accent-color: var(--blue);
}
.role-copy {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}
.role-copy b {
  font-size: 12px;
  color: var(--text);
}
.role-copy small {
  font-size: 10px;
  line-height: 1.35;
  color: var(--text-3);
}
@media (max-width: 560px) {
  .role-options {
    grid-template-columns: 1fr;
  }
}
.dialog-error {
  color: var(--up);
  font-size: 11.5px;
  padding: 8px 10px;
  border-radius: 7px;
  background: var(--up-soft);
  border: 1px solid rgba(255, 77, 94, 0.24);
}
.hint {
  margin: 0;
  color: var(--text-3);
  font-size: 10.5px;
  line-height: 1.5;
}
.dialog-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 3px;
}
.modal-overlay {
  position: fixed;
  inset: 0;
  z-index: 130;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
  background: rgba(3, 6, 11, 0.66);
  backdrop-filter: blur(5px);
}
.spin {
  animation: spin 0.9s linear infinite;
}
@media (max-width: 720px) {
  .head-panel {
    align-items: flex-start;
  }
}
</style>
