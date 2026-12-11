import { onBeforeUnmount, onMounted, ref } from 'vue'

interface PollingOptions {
  immediate?: boolean
}

/**
 * 自适应轮询：
 * - 递归 setTimeout，每轮重新读取 interval（交易时段 2s / 休市 30s 自动切换）
 * - 页面隐藏时跳过本轮，避免后台标签页无谓请求
 * - 连续失败时指数退避（带 ±20% 抖动），上限为 max(30s, 8×基础间隔），成功后复位
 * - 运行中调用 refresh() 会排队一次尾随执行，不再被静默丢弃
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
  let consecutiveErrors = 0
  let trailing: { promise: Promise<void>; resolve: () => void } | null = null

  function nextDelay(): number {
    const base = Math.max(500, interval())
    if (consecutiveErrors === 0) return base
    const cap = Math.max(30_000, base * 8)
    const backoff = Math.min(cap, base * 2 ** consecutiveErrors)
    // ±20% 抖动，避免多客户端在故障恢复时同刻重试
    return Math.round(backoff * (0.8 + Math.random() * 0.4))
  }

  async function run(): Promise<void> {
    if (stopped) return
    if (running.value) {
      // 已有轮次在跑：排队一次尾随执行，refresh() 的调用方等到它完成
      if (!trailing) {
        let resolve!: () => void
        const promise = new Promise<void>((r) => {
          resolve = r
        })
        trailing = { promise, resolve }
      }
      return trailing.promise
    }
    running.value = true
    try {
      await task()
      lastUpdated.value = new Date()
      error.value = ''
      consecutiveErrors = 0
    } catch (e) {
      error.value = e instanceof Error ? e.message : '请求失败'
      consecutiveErrors += 1
    } finally {
      running.value = false
      if (trailing && !stopped) {
        const pending = trailing
        trailing = null
        void run().then(pending.resolve, pending.resolve)
      } else if (trailing) {
        trailing.resolve()
        trailing = null
      }
    }
  }

  function schedule() {
    window.clearTimeout(timer)
    if (stopped) return
    timer = window.setTimeout(async () => {
      if (!document.hidden) await run()
      schedule()
    }, nextDelay())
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
    trailing?.resolve()
    trailing = null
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
