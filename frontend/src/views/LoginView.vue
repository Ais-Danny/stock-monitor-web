<script setup lang="ts">
import { nextTick, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ApiError } from '@/api/client'
import { useAuthStore } from '@/stores/auth'
import AppIcon from '@/components/AppIcon.vue'

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()

const username = ref('')
const password = ref('')
const loading = ref(false)
const error = ref('')
const usernameInput = ref<HTMLInputElement | null>(null)

function safeRedirect(): string {
  const target = typeof route.query.redirect === 'string' ? route.query.redirect : ''
  return target.startsWith('/') && !target.startsWith('//') ? target : '/watchlist'
}

async function submit() {
  if (loading.value) return
  error.value = ''
  const name = username.value.trim()
  if (!name || !password.value) {
    error.value = '请输入用户名和密码'
    return
  }
  loading.value = true
  try {
    const user = await auth.login(name, password.value)
    if (user.must_change_password) {
      await router.replace({ name: 'change-password', query: { first: '1' } })
    } else {
      await router.replace(safeRedirect())
    }
  } catch (e) {
    if (e instanceof ApiError && e.status === 401) {
      error.value = '用户名或密码错误'
    } else if (e instanceof ApiError && e.status === 429) {
      error.value = '失败次数过多，请稍后再试'
    } else {
      error.value = e instanceof Error ? e.message : '登录失败'
    }
  } finally {
    loading.value = false
  }
}

onMounted(() => nextTick(() => usernameInput.value?.focus()))
</script>

<template>
  <div class="auth-page">
    <div class="auth-glow glow-a" />
    <div class="auth-glow glow-b" />

    <section class="auth-card">
      <div class="auth-brand">
        <div class="auth-logo">A</div>
        <div>
          <h1>A股监控</h1>
          <p>STOCK MONITOR · 实时行情 / 连板梯队 / 情绪周期</p>
        </div>
      </div>

      <form class="auth-form" @submit.prevent="submit">
        <label class="auth-field">
          <span>用户名</span>
          <input
            ref="usernameInput"
            v-model="username"
            class="field"
            autocomplete="username"
            placeholder="请输入用户名"
          />
        </label>
        <label class="auth-field">
          <span>密码</span>
          <input
            v-model="password"
            class="field"
            type="password"
            autocomplete="current-password"
            placeholder="请输入密码"
          />
        </label>

        <div v-if="error" class="auth-error">
          <AppIcon name="warning" :size="15" />
          {{ error }}
        </div>

        <button class="btn btn-primary auth-submit" type="submit" :disabled="loading">
          <span v-if="loading" class="spinner" />
          <AppIcon v-else name="star" :size="16" />
          {{ loading ? '登录中…' : '登录' }}
        </button>
      </form>

      <div class="auth-foot">
        账号由管理员创建，不开放自助注册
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
    radial-gradient(900px 500px at 15% 10%, rgba(79, 157, 255, 0.12), transparent 60%),
    radial-gradient(700px 420px at 85% 90%, rgba(244, 201, 107, 0.07), transparent 60%),
    var(--bg);
}
.auth-glow {
  position: absolute;
  border-radius: 50%;
  filter: blur(90px);
  pointer-events: none;
}
.glow-a {
  width: 380px;
  height: 380px;
  left: -120px;
  top: -100px;
  background: rgba(79, 157, 255, 0.16);
}
.glow-b {
  width: 300px;
  height: 300px;
  right: -100px;
  bottom: -100px;
  background: rgba(255, 77, 94, 0.1);
}
.auth-card {
  position: relative;
  z-index: 1;
  width: min(440px, 100%);
  padding: 30px 30px 24px;
  border-radius: 20px;
  border: 1px solid var(--border-strong);
  background: linear-gradient(180deg, rgba(23, 32, 46, 0.96), rgba(12, 18, 28, 0.97));
  box-shadow: 0 30px 80px rgba(0, 0, 0, 0.45);
  backdrop-filter: blur(14px);
}
.auth-brand {
  display: flex;
  align-items: center;
  gap: 13px;
  margin-bottom: 26px;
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
  font-size: 21px;
  letter-spacing: 0.5px;
}
.auth-brand p {
  margin: 4px 0 0;
  color: var(--text-3);
  font-size: 10.5px;
  letter-spacing: 0.6px;
}
.auth-form {
  display: flex;
  flex-direction: column;
  gap: 15px;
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
  letter-spacing: 0.4px;
}
.auth-field .field {
  height: 42px;
  font-size: 14px;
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
  font-size: 14px;
}
.auth-foot {
  margin-top: 20px;
  padding-top: 15px;
  border-top: 1px solid var(--border);
  text-align: center;
  color: var(--text-3);
  font-size: 10.5px;
}
@media (max-width: 520px) {
  .auth-page {
    padding: 16px;
  }
  .auth-card {
    padding: 24px 20px 20px;
  }
}
</style>
