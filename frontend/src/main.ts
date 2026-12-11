import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import router from './router'
import { setPasswordChangeHandler, setUnauthorizedHandler } from './api/client'
import { useAuthStore } from './stores/auth'
import './styles/main.css'

const pinia = createPinia()
const app = createApp(App)
app.use(pinia)

const auth = useAuthStore(pinia)

setUnauthorizedHandler(() => {
  auth.clear()
  const current = router.currentRoute.value
  if (current.name !== 'login') {
    router.replace({
      name: 'login',
      query: { redirect: current.fullPath },
    })
  }
})

setPasswordChangeHandler(() => {
  auth.requirePasswordChange()
  const current = router.currentRoute.value
  if (current.name !== 'change-password') {
    router.replace({ name: 'change-password' })
  }
})

app.use(router)
app.mount('#app')
