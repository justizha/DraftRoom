<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import VChart from 'vue-echarts'
import { use } from 'echarts/core'
import { ScatterChart } from 'echarts/charts'
import { GridComponent, TooltipComponent, MarkLineComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import { useFilters } from '../stores/filters'

use([ScatterChart, GridComponent, TooltipComponent, MarkLineComponent, CanvasRenderer])

interface Hero { id: number; name: string; pick: number; win: number; ban: number }

const filters = useFilters()
const heroes = ref<Hero[]>([])
const fetchedAt = ref('')
const minPick = ref(0.2)
const sortKey = ref<keyof Hero>('win')
const sortDesc = ref(true)

// Hero portraits from the hero_catalog export, keyed by hero id.
// Missing file or hero = no image; the table still works.
const portraits = ref<Record<number, string>>({})

onMounted(async () => {
  filters.load()
  try {
    const res = await fetch('/data/hero_catalog/default.json')
    if (!res.ok) return
    const json: { art: { hero_id: number; head: string | null }[] } = await res.json()
    portraits.value = Object.fromEntries(
      json.art.filter(a => a.head).map(a => [a.hero_id, a.head as string]),
    )
  } catch { /* no catalog exported yet */ }
})

watch(
  () => filters.currentFile,
  async (file) => {
    if (!file) { heroes.value = []; return }
    const res = await fetch(`/data/${file}`)
    const json = await res.json()
    heroes.value = json.heroes
    fetchedAt.value = json.fetched_at
  },
  { immediate: true },
)

const filtered = computed(() => heroes.value.filter(h => h.pick >= minPick.value))

const sorted = computed(() => {
  const k = sortKey.value
  const dir = sortDesc.value ? -1 : 1
  return [...filtered.value].sort((a, b) =>
    typeof a[k] === 'string'
      ? dir * String(a[k]).localeCompare(String(b[k]))
      : dir * ((a[k] as number) - (b[k] as number)),
  )
})

function sortBy(k: keyof Hero) {
  if (sortKey.value === k) sortDesc.value = !sortDesc.value
  else { sortKey.value = k; sortDesc.value = true }
}

const option = computed(() => ({
  tooltip: {
    formatter: (p: { data: [number, number, number, string, string?] }) =>
      (p.data[4] ? `<img src="${p.data[4]}" width="40" height="40" style="border-radius:6px;display:block;margin-bottom:4px" />` : '') +
      `${p.data[3]}<br/>Pick ${p.data[0]}%<br/>Win ${p.data[1]}%<br/>Ban ${p.data[2]}%`,
  },
  grid: { left: 60, right: 30, top: 30, bottom: 60 },
  xAxis: { type: 'value', name: 'Pick rate (%)', nameLocation: 'middle', nameGap: 35, scale: true },
  yAxis: { type: 'value', name: 'Win rate (%)', nameLocation: 'middle', nameGap: 45, scale: true },
  series: [{
    type: 'scatter',
    data: filtered.value.map(h => [h.pick, h.win, h.ban, h.name, portraits.value[h.id]]),
    symbolSize: (d: [number, number, number, string]) => 6 + Math.sqrt(d[2]) * 3,
    markLine: { silent: true, symbol: 'none', data: [{ yAxis: 50 }] },
  }],
}))
</script>

<template>
  <section>
    <h1>Hero Meta</h1>

    <div class="controls">
      <label>Days
        <select v-model="filters.days">
          <option v-for="d in filters.dayOptions" :key="d" :value="d">{{ d }}</option>
        </select>
      </label>
      <label>Rank
        <select v-model="filters.rank">
          <option v-for="r in filters.rankOptions" :key="r" :value="r">{{ r }}</option>
        </select>
      </label>
      <label>Min pick (%)
        <input v-model.number="minPick" type="number" step="0.1" min="0" />
      </label>
      <span class="muted">{{ filtered.length }} heroes &middot; fetched {{ fetchedAt }}</span>
    </div>

    <p v-if="!filters.currentFile" class="muted">
      No data for this combination. Run <code>uv run mlbb-stats export-all</code> in backend/.
    </p>

    <v-chart class="chart" :option="option" autoresize />

    <table>
      <thead>
        <tr>
          <th @click="sortBy('name')">Hero</th>
          <th @click="sortBy('win')">Win %</th>
          <th @click="sortBy('pick')">Pick %</th>
          <th @click="sortBy('ban')">Ban %</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="h in sorted" :key="h.id">
          <td>
            <span class="hero">
              <img v-if="portraits[h.id]" :src="portraits[h.id]" :alt="h.name" class="portrait" loading="lazy" />
              <span v-else class="portrait" />
              {{ h.name }}
            </span>
          </td>
          <td>{{ h.win.toFixed(2) }}</td>
          <td>{{ h.pick.toFixed(2) }}</td>
          <td>{{ h.ban.toFixed(2) }}</td>
        </tr>
      </tbody>
    </table>
  </section>
</template>

<style scoped>
.controls { display: flex; flex-wrap: wrap; gap: 16px; align-items: center; margin-bottom: 8px; }
.controls input { width: 70px; }
.chart { height: 480px; margin: 16px 0; }
.muted { opacity: 0.6; font-size: 0.9rem; }
table { width: 100%; border-collapse: collapse; }
th, td { padding: 6px 10px; text-align: right; border-bottom: 1px solid #8884; }
th:first-child, td:first-child { text-align: left; }
th { cursor: pointer; user-select: none; }
.hero { display: inline-flex; align-items: center; gap: 10px; }
.portrait { width: 32px; height: 32px; border-radius: 6px; object-fit: cover; background: #8882; flex: none; }
</style>