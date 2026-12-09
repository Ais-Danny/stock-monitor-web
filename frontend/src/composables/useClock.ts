import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { getSession, type SessionInfo } from '@/utils/market'

/** 每秒跳动的时钟 + 当前交易时段。 */
export function useClock() {
  const now = ref(new Date())
  let timer: number | undefined

  onMounted(() => {
    timer = window.setInterval(() => {
      now.value = new Date()
    }, 1000)
  })
  onBeforeUnmount(() => {
    if (timer) window.clearInterval(timer)
  })

  const session = computed<SessionInfo>(() => getSession(now.value))
  const timeText = computed(() =>
    new Intl.DateTimeFormat('zh-CN', {
      timeZone: 'Asia/Shanghai',
      hour12: false,
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    }).format(now.value),
  )
  const dateText = computed(() =>
    new Intl.DateTimeFormat('zh-CN', {
      timeZone: 'Asia/Shanghai',
      month: '2-digit',
      day: '2-digit',
      weekday: 'short',
    }).format(now.value),
  )

  return { now, session, timeText, dateText }
}
