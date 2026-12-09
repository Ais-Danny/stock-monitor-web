import { onBeforeUnmount, onMounted, ref } from 'vue'

interface PollingOptions {
  immediate?: boolean
}

/**
 * 自适应轮询：
 * - 递归 setTimeout，每轮重新读取 interval（交易时段 2s / 休市 30s 自动切换）
 * - 页面隐藏时跳过本轮，避免后台标签页无谓请求
 * - running / lastUpdated / error 暴露给界面展示状态
 */
export function usePolling(
  task: () => Promise<void> | void,
  interval: () => number,
  options: PollingOptions = {},
) {
  const lastUpdated = ref<Date | null>(null)
  const running = ref(false)
  const error = ref('')
  let timer: number | undefined
  let stopped = false

  async function run() {
    if (stopped || running.value) return
    running.value = true
    try {
      await task()
      lastUpdated.value = new Date()
      error.value = ''
    } catch (e) {
      error.value = e instanceof Error ? e.message : '请求失败'
    } finally {
      running.value = false
    }
  }

  function schedule() {
    window.clearTimeout(timer)
    if (stopped) return
    timer = window.setTimeout(async () => {
      if (!document.hidden) await run()
      schedule()
    }, Math.max(500, interval()))
  }

  function refresh() {
    return run()
  }

  function start() {
    stopped = false
    if (options.immediate !== false) void run()
    schedule()
  }

  function stop() {
    stopped = true
    window.clearTimeout(timer)
  }

  function onVisibilityChange() {
    if (document.hidden) return
    void run()
    schedule()
  }

  onMounted(() => document.addEventListener('visibilitychange', onVisibilityChange))
  onBeforeUnmount(() => document.removeEventListener('visibilitychange', onVisibilityChange))
  onMounted(start)
  onBeforeUnmount(stop)

  return { refresh, start, stop, lastUpdated, running, error }
}
