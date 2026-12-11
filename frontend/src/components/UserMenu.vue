<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useSessionStore } from '@/stores/session'
import { useUiStore } from '@/stores/ui'
import AppIcon from './AppIcon.vue'

const auth = useAuthStore()
const session = useSessionStore()
const ui = useUiStore()
const router = useRouter()

const open = ref(false)
const root = ref<HTMLElement | null>(null)
const busy = ref(false)

const displayName = computed(
  () => auth.user?.display_name || auth.user?.username || '用户',
)
const initial = computed(() => displayName.value.slice(0, 1).toUpperCase())

function toggle() {
  open.value = !open.value
}

function close() {
  open.value = false
}

async function goChangePassword() {
  close()
  await router.push({ name: 'change-password' })
}

async function goAdmin() {
  close()
  await router.push({ name: 'admin-users' })
}

async function logout() {
  if (busy.value) return
  busy.value = true
  close()
  try {
    await auth.logout()
  } catch {
    // 即使接口失败也清理本地会话
  } finally {
    session.clear()
    busy.value = false
    await router.replace({ name: 'login' })
  }
}

function onDocumentClick(event: MouseEvent) {
  if (!open.value) return
  if (root.value && !root.value.contains(event.target as Node)) close()
}

onMounted(() => document.addEventListener('click', onDocumentClick))
onBeforeUnmount(() => document.removeEventListener('click', onDocumentClick))
</script>

<template>
  <div ref="root" class="user-menu">
    <button class="user-trigger" :title="displayName" @click.stop="toggle">
      <span class="avatar">{{ initial }}</span>
      <span class="user-name">{{ displayName }}</span>
      <AppIcon name="chevron" :size="13" class="chevron" :class="{ open }" />
    </button>

    <Transition name="menu">
      <div v-if="open" class="menu-pop" @click.stop>
        <div class="menu-head">
          <div class="menu-name">{{ displayName }}</div>
          <div class="menu-meta">
            <span class="num">@{{ auth.user?.username }}</span>
            <span v-if="auth.isAdmin" class="tag tag-gold">管理员</span>
          </div>
        </div>
        <button class="menu-item" @click="goChangePassword">
          <AppIcon name="key" :size="15" />
          修改密码
        </button>
        <button v-if="auth.isAdmin" class="menu-item" @click="goAdmin">
          <AppIcon name="users" :size="15" />
          用户管理
        </button>
        <div class="menu-sep" />
        <button class="menu-item danger" :disabled="busy" @click="logout">
          <AppIcon name="logout" :size="15" />
          退出登录
        </button>
      </div>
    </Transition>
  </div>
</template>

<style scoped>
.user-menu {
  position: relative;
  flex: 0 0 auto;
}
.user-trigger {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  height: 34px;
  padding: 0 9px 0 5px;
  border-radius: 9px;
  border: 1px solid var(--border);
  background: rgba(255, 255, 255, 0.03);
  color: var(--text-2);
  font-size: 12px;
  font-weight: 600;
  transition: all 0.15s ease;
}
.user-trigger:hover {
  color: var(--text);
  border-color: var(--border-strong);
  background: rgba(255, 255, 255, 0.06);
}
.avatar {
  width: 24px;
  height: 24px;
  border-radius: 7px;
  display: grid;
  place-items: center;
  color: #07111f;
  background: linear-gradient(135deg, #8ec5ff, #4f9dff);
  font-size: 11px;
  font-weight: 800;
}
.user-name {
  max-width: 82px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.chevron {
  color: var(--text-3);
  transition: transform 0.18s ease;
}
.chevron.open {
  transform: rotate(180deg);
}
.menu-pop {
  position: absolute;
  right: 0;
  top: calc(100% + 8px);
  width: 205px;
  padding: 6px;
  border-radius: 12px;
  border: 1px solid var(--border-strong);
  background: rgba(17, 24, 36, 0.98);
  box-shadow: var(--shadow);
  backdrop-filter: blur(14px);
  z-index: 80;
}
.menu-head {
  padding: 9px 10px 10px;
  border-bottom: 1px solid var(--border);
  margin-bottom: 4px;
}
.menu-name {
  font-size: 13px;
  font-weight: 700;
  color: var(--text);
}
.menu-meta {
  display: flex;
  align-items: center;
  gap: 7px;
  margin-top: 3px;
  color: var(--text-3);
  font-size: 10px;
}
.menu-item {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 8px 10px;
  border: none;
  border-radius: 7px;
  background: transparent;
  color: var(--text-2);
  font-size: 12px;
  text-align: left;
}
.menu-item:hover {
  color: var(--text);
  background: rgba(255, 255, 255, 0.06);
}
.menu-item.danger {
  color: var(--up);
}
.menu-item.danger:hover {
  background: var(--up-soft);
}
.menu-item:disabled {
  opacity: 0.5;
}
.menu-sep {
  height: 1px;
  background: var(--border);
  margin: 4px 6px;
}
.menu-enter-active,
.menu-leave-active {
  transition: opacity 0.15s ease, transform 0.15s ease;
}
.menu-enter-from,
.menu-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}
@media (max-width: 720px) {
  .user-name,
  .chevron {
    display: none;
  }
  .user-trigger {
    padding: 0 5px;
  }
}
</style>
