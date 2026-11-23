import { ref, watch, type Ref } from 'vue'
import { kv } from '../platform'

export function usePref<T extends string>(
  key: string,
  fallback: T,
  allowed?: readonly T[],
): Ref<T> {
  const stored = kv.get<T>(key, fallback)
  const state = ref(allowed && !allowed.includes(stored) ? fallback : stored) as Ref<T>
  watch(state, (value) => kv.set(key, value))
  return state
}