import { shallowRef, watchEffect } from 'vue'
import { ApiError } from '../data/api'

export function useLoad<T>(load: (signal: AbortSignal) => Promise<T>) {
  const data = shallowRef<T | null>(null)
  const error = shallowRef<string | null>(null)
  const loading = shallowRef(false)

  watchEffect((onCleanup) => {
    const controller = new AbortController()
    onCleanup(() => controller.abort())
    loading.value = true
    error.value = null
    load(controller.signal)
      .then((result) => {
        if (!controller.signal.aborted) data.value = result
      })
      .catch((e: unknown) => {
        if (controller.signal.aborted) return
        data.value = null
        error.value = e instanceof ApiError || e instanceof Error ? e.message : String(e)
      })
      .finally(() => {
        if (!controller.signal.aborted) loading.value = false
      })
  })

  return { data, error, loading }
}