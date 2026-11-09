import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

interface ManifestEntry {
  file: string
  params: Record<string, string>
  fetched_at: string
}
type Manifest = Record<string, ManifestEntry[]>

const RANK_ORDER = ['all', 'epic', 'legend', 'mythic', 'honor', 'glory']

export const useFilters = defineStore('filters', () => {
  const manifest = ref<Manifest>({})
  const loaded = ref(false)
  const days = ref('7')
  const rank = ref('all')

  async function load() {
    if (loaded.value) return
    const res = await fetch('/data/manifest.json')
    manifest.value = await res.json()
    loaded.value = true
  }

  const entries = computed(() => manifest.value['hero_rank'] ?? [])

  const dayOptions = computed(() =>
    [...new Set(entries.value.map(e => e.params.days))].sort((a, b) => Number(a) - Number(b)),
  )
  const rankOptions = computed(() =>
    [...new Set(entries.value.map(e => e.params.rank))].sort(
      (a, b) => RANK_ORDER.indexOf(a) - RANK_ORDER.indexOf(b),
    ),
  )
  const currentFile = computed(
    () => entries.value.find(e => e.params.days === days.value && e.params.rank === rank.value)?.file,
  )

  return { days, rank, load, dayOptions, rankOptions, currentFile }
})