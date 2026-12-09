import { onBeforeUnmount, onMounted, ref } from 'vue'

/** 响应式媒体查询（初始化时即读取，避免移动端首帧闪出桌面布局）。 */
export function useMediaQuery(query: string) {
  const matches = ref(
    typeof window !== 'undefined' ? window.matchMedia(query).matches : false,
  )
  let mql: MediaQueryList | null = null

  const update = () => {
    matches.value = mql?.matches ?? false
  }

  onMounted(() => {
    mql = window.matchMedia(query)
    update()
    mql.addEventListener('change', update)
  })

  onBeforeUnmount(() => {
    mql?.removeEventListener('change', update)
  })

  return matches
}
