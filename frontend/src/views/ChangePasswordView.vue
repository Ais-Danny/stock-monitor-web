<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ApiError } from '@/api/client'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import AppIcon from '@/components/AppIcon.vue'

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()
const ui = useUiStore()

const current = ref('')
const next = ref('')
const confirm = ref('')
const loading = ref(false)
const error = ref('')

const firstLogin = computed(
  () => auth.mustChangePassword || route.query.first === '1',
)

function safeRedirect(): string {
  const target = typeof route.query.redirect === 'string' ? route.query.redirect : ''
  return target.startsWith('/') && !target.startsWith('//') ? target : '/watchlist'
}

async function submit() {
  if (loading.value) return
  error.value = ''
  if (!current.value) {
    error.value = '请输入当前密码'
    return
  }
  if (next.value.length < 8) {
    error.value = '新密码至少需要 8 位'
    return
  }
  if (next.value === 'admin') {
    error.value = '不能继续使用 admin 作为密码'
    return
  }
  if (next.value !== confirm.value) {
    error.value = '两次输入的新密码不一致'
    return
  }
  loading.value = true
  try {
    await auth.changePassword(current.value, next.value)
    ui.notify('密码已更新', 'success')
    await router.replace(safeRedirect())
  } catch (e) {
    if (e instanceof ApiError && e.status === 400) {
      error.value = e.message
    } else {
      error.value = e instanceof Error ? e.message : '修改失败'
    }
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="auth-page">
    <div class="auth-glow" />
    <section class="auth-card">
      <div class="auth-brand">
        <div class="auth-logo">A</div>
        <div>
          <h1>{{ firstLogin ? '首次登录 · 修改密码' : '修改密码' }}</h1>
          <p>
            {{ firstLogin ? '为了账号安全，请先修改初始密码' : '请输入当前密码并设置新密码' }}
          </p>
        </div>
      </div>

      <form class="auth-form" @submit.prevent="submit">
        <label class="auth-field">
          <span>当前密码</span>
          <input
            v-model="current"
            class="field"
            type="password"
            autocomplete="current-password"
            placeholder="当前密码"
          />
        </label>
        <label class="auth-field">
          <span>新密码</span>
          <input
            v-model="next"
            class="field"
            type="password"
            autocomplete="new-password"
            placeholder="至少 8 位，不能使用 admin"
          />
        </label>
        <label class="auth-field">
          <span>确认新密码</span>
          <input
            v-model="confirm"
            class="field"
            type="password"
            autocomplete="new-password"
            placeholder="再次输入新密码"
          />
        </label>

        <div v-if="error" class="auth-error">
          <AppIcon name="warning" :size="15" />
          {{ error }}
        </div>

        <button class="btn btn-primary auth-submit" type="submit" :disabled="loading">
          <span v-if="loading" class="spinner" />
          <AppIcon v-else name="check" :size="16" />
          {{ loading ? '保存中…' : '保存新密码' }}
        </button>
      </form>

      <div class="auth-foot">
        <button
          v-if="!firstLogin"
          class="link-btn"
          type="button"
          @click="router.push('/watchlist')"
        >
          返回自选行情
        </button>
        <span v-else>修改成功后才能进入业务页面</span>
      </div>
    </section>
  </div>
</template>

<style scoped>
.auth-page {
  position: relative;
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  overflow: hidden;
  background:
    radial-gradient(900px 500px at 20% 10%, rgba(79, 157, 255, 0.12), transparent 60%),
    var(--bg);
}
.auth-glow {
  position: absolute;
  width: 360px;
  height: 360px;
  left: -80px;
  top: -80px;
  border-radius: 50%;
  background: rgba(79, 157, 255, 0.14);
  filter: blur(90px);
  pointer-events: none;
}
.auth-card {
  position: relative;
  z-index: 1;
  width: min(440px, 100%);
  padding: 30px;
  border-radius: 20px;
  border: 1px solid var(--border-strong);
  background: linear-gradient(180deg, rgba(23, 32, 46, 0.96), rgba(12, 18, 28, 0.97));
  box-shadow: 0 30px 80px rgba(0, 0, 0, 0.45);
}
.auth-brand {
  display: flex;
  align-items: center;
  gap: 13px;
  margin-bottom: 24px;
}
.auth-logo {
  width: 46px;
  height: 46px;
  flex: 0 0 46px;
  border-radius: 13px;
  display: grid;
  place-items: center;
  font-family: var(--mono);
  font-size: 24px;
  font-weight: 800;
  color: #07111f;
  background: linear-gradient(135deg, #8ec5ff, #4f9dff 55%, #6f7dfb);
  box-shadow: 0 8px 24px rgba(79, 157, 255, 0.35);
}
.auth-brand h1 {
  margin: 0;
  font-size: 19px;
}
.auth-brand p {
  margin: 4px 0 0;
  color: var(--text-3);
  font-size: 11px;
}
.auth-form {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.auth-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.auth-field > span {
  color: var(--text-2);
  font-size: 12px;
  font-weight: 600;
}
.auth-field .field {
  height: 40px;
}
.auth-error {
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 9px 11px;
  border-radius: 8px;
  border: 1px solid rgba(255, 77, 94, 0.28);
  background: var(--up-soft);
  color: #ff9aa4;
  font-size: 12px;
}
.auth-submit {
  height: 42px;
  margin-top: 4px;
}
.auth-foot {
  margin-top: 18px;
  padding-top: 14px;
  border-top: 1px solid var(--border);
  text-align: center;
  color: var(--text-3);
  font-size: 10.5px;
}
.link-btn {
  border: none;
  background: transparent;
  color: var(--blue);
  font-size: 11px;
  cursor: pointer;
}
</style>
