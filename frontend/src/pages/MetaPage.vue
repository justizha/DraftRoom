<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import VChart from 'vue-echarts'
import { use } from 'echarts/core'
import type { ECElementEvent } from 'echarts/core'
import { ScatterChart } from 'echarts/charts'
import {
  GridComponent,
  TooltipComponent,
  MarkLineComponent,
  MarkAreaComponent,
} from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import { ArrowDown, ArrowUp, ArrowUpDown } from 'lucide-vue-next'
import { useFilters } from '../stores/filters'

use([ScatterChart, GridComponent, TooltipComponent, MarkLineComponent, MarkAreaComponent, CanvasRenderer])

// `role` (string) or `roles` (string[]) are optional: if your export has neither,
// the role chips simply don't render.
interface Hero {
  id: number
  name: string
  pick: number
  win: number
  ban: number
  role?: string
  roles?: string[]
}
type SortKey = 'name' | 'win' | 'pick' | 'ban'
// [pick, win, ban, name, portrait, id]
type Point = [number, number, number, string, string | undefined, number]

const filters = useFilters()
const heroes = ref<Hero[]>([])
const fetchedAt = ref('')
const loadError = ref('')
const minPick = ref(0.2)
const sortKey = ref<SortKey>('win')
const sortDesc = ref(true)
const selectedRoles = ref<string[]>([])
const hoveredId = ref<number | null>(null)
const selectedId = ref<number | null>(null)
const chartRef = ref<InstanceType<typeof VChart> | null>(null)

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
    loadError.value = ''
    if (!file) { heroes.value = []; return }
    try {
      const res = await fetch(`/data/${file}`)
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const json = await res.json()
      heroes.value = json.heroes
      fetchedAt.value = json.fetched_at
    } catch (e) {
      heroes.value = []
      loadError.value = e instanceof Error ? e.message : 'Failed to load data'
    }
  },
  { immediate: true },
)

/* ---------- roles ---------- */
const rolesOf = (h: Hero): string[] => h.roles?.length ? h.roles : h.role ? [h.role] : []

const roleCounts = computed(() => {
  const counts = new Map<string, number>()
  for (const h of heroes.value) for (const r of rolesOf(h)) counts.set(r, (counts.get(r) ?? 0) + 1)
  return [...counts.entries()].sort((a, b) => a[0].localeCompare(b[0]))
})

function toggleRole(r: string) {
  const i = selectedRoles.value.indexOf(r)
  if (i >= 0) selectedRoles.value.splice(i, 1)
  else selectedRoles.value.push(r)
}

/* ---------- filtering / sorting ---------- */
const filtered = computed(() =>
  heroes.value.filter(h =>
    h.pick >= minPick.value &&
    (!selectedRoles.value.length || rolesOf(h).some(r => selectedRoles.value.includes(r))),
  ),
)

const sorted = computed(() => {
  const k = sortKey.value
  const dir = sortDesc.value ? -1 : 1
  return [...filtered.value].sort((a, b) =>
    k === 'name' ? dir * a.name.localeCompare(b.name) : dir * (a[k] - b[k]),
  )
})

function sortBy(k: SortKey) {
  if (sortKey.value === k) sortDesc.value = !sortDesc.value
  else { sortKey.value = k; sortDesc.value = true }
}
const ariaSort = (k: SortKey) =>
  sortKey.value !== k ? 'none' : sortDesc.value ? 'descending' : 'ascending'

/* ---------- summary cards ---------- */
const median = (xs: number[]) => {
  if (!xs.length) return 0
  const s = [...xs].sort((a, b) => a - b)
  const m = Math.floor(s.length / 2)
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2
}
const medianPick = computed(() => median(filtered.value.map(h => h.pick)))

const best = (list: Hero[], key: 'win' | 'pick' | 'ban') =>
  list.reduce<Hero | null>((a, h) => (!a || h[key] > a[key] ? h : a), null)

const cards = computed(() => {
  const list = filtered.value
  const gem = best(list.filter(h => h.pick < medianPick.value && h.win > 50), 'win')
  const win = best(list, 'win')
  const pick = best(list, 'pick')
  const ban = best(list, 'ban')
  return [
    { label: 'Highest win rate', hero: win, value: win && `${win.win.toFixed(2)}%` },
    { label: 'Most picked', hero: pick, value: pick && `${pick.pick.toFixed(2)}%` },
    { label: 'Most banned', hero: ban, value: ban && `${ban.ban.toFixed(2)}%` },
    { label: 'Hidden gem', hero: gem, value: gem && `${gem.win.toFixed(2)}% win` },
  ]
})

/* ---------- chart <-> table linking ---------- */
const indexOfHero = (id: number) => filtered.value.findIndex(h => h.id === id)

function highlight(id: number) {
  hoveredId.value = id
  const dataIndex = indexOfHero(id)
  if (dataIndex < 0) return
  chartRef.value?.dispatchAction({ type: 'highlight', seriesIndex: 0, dataIndex })
  chartRef.value?.dispatchAction({ type: 'showTip', seriesIndex: 0, dataIndex })
}
function unhighlight() {
  const id = hoveredId.value
  hoveredId.value = null
  if (id === null) return
  const dataIndex = indexOfHero(id)
  if (dataIndex >= 0) chartRef.value?.dispatchAction({ type: 'downplay', seriesIndex: 0, dataIndex })
  chartRef.value?.dispatchAction({ type: 'hideTip' })
}

async function select(id: number, scroll = true) {
  selectedId.value = selectedId.value === id ? null : id
  if (scroll && selectedId.value !== null) {
    await nextTick()
    document.getElementById(`hero-row-${id}`)?.scrollIntoView({ block: 'center', behavior: 'smooth' })
  }
}

function isPointData(data: ECElementEvent['data']): data is Point {
  return Array.isArray(data) && typeof data[5] === 'number'
}
function onChartOver(p: ECElementEvent) {
  if (p.componentType === 'series' && isPointData(p.data)) hoveredId.value = p.data[5]
}
function onChartClick(p: ECElementEvent) {
  if (p.componentType === 'series' && isPointData(p.data)) select(p.data[5])
}

/* ---------- chart option ---------- */
const escapeHtml = (s: string) =>
  s.replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]!)

const option = computed(() => {
  const list = filtered.value
  const picks = list.map(h => h.pick)
  const wins = list.map(h => h.win)
  const xMin = Math.max(0, Math.floor(Math.min(...picks, medianPick.value) - 1))
  const xMax = Math.ceil(Math.max(...picks, medianPick.value) + 1)
  const yMin = Math.floor(Math.min(...wins, 50) - 1)
  const yMax = Math.ceil(Math.max(...wins, 50) + 1)
  const mx = medianPick.value

  const area = (
    name: string,
    x: [number, number],
    y: [number, number],
    position: string,
    color: string,
  ) => [
    { name, xAxis: x[0], yAxis: y[0], itemStyle: { color }, label: { position } },
    { xAxis: x[1], yAxis: y[1] },
  ]

  const accent = '#facc15'

  return {
    tooltip: {
      formatter: (p: { data: Point }) =>
        (p.data[4]
          ? `<img src="${escapeHtml(p.data[4])}" width="40" height="40" style="border-radius:6px;display:block;margin-bottom:4px" />`
          : '') +
        `${escapeHtml(p.data[3])}<br/>Pick ${p.data[0]}%<br/>Win ${p.data[1]}%<br/>Ban ${p.data[2]}%`,
    },
    grid: { left: 60, right: 30, top: 30, bottom: 60 },
    xAxis: { type: 'value', name: 'Pick rate (%)', nameLocation: 'middle', nameGap: 35, min: xMin, max: xMax },
    yAxis: { type: 'value', name: 'Win rate (%)', nameLocation: 'middle', nameGap: 45, min: yMin, max: yMax },
    series: [{
      type: 'scatter',
      data: list.map(h => {
        const point: Point = [h.pick, h.win, h.ban, h.name, portraits.value[h.id], h.id]
        return h.id === selectedId.value
          ? { value: point, itemStyle: { borderColor: accent, borderWidth: 3 } }
          : point
      }),
      symbolSize: (d: Point) => 6 + Math.sqrt(d[2]) * 3,
      itemStyle: { opacity: 0.8 },
      emphasis: {
        focus: 'self',
        itemStyle: { opacity: 1, borderColor: accent, borderWidth: 3, shadowBlur: 12, shadowColor: accent },
      },
      markArea: {
        silent: true,
        label: { color: 'rgba(136,136,136,0.9)', fontSize: 12, fontWeight: 600 },
        data: [
          area('Hidden gems', [xMin, mx], [50, yMax], 'insideTopLeft', 'rgba(34,197,94,0.07)'),
          area('Meta picks', [mx, xMax], [50, yMax], 'insideTopRight', 'rgba(59,130,246,0.07)'),
          area('Overrated', [mx, xMax], [yMin, 50], 'insideBottomRight', 'rgba(239,68,68,0.07)'),
          area('Weak', [xMin, mx], [yMin, 50], 'insideBottomLeft', 'rgba(136,136,136,0.06)'),
        ],
      },
      markLine: {
        silent: true,
        symbol: 'none',
        lineStyle: { type: 'dashed', color: '#8888' },
        label: { color: 'rgba(136,136,136,0.9)', fontSize: 11 },
        data: [
          { yAxis: 50, label: { formatter: '50%', position: 'insideEndTop' } },
          { xAxis: mx, label: { formatter: `median ${mx.toFixed(1)}%`, position: 'insideEndTop' } },
        ],
      },
    }],
  }
})

/* ---------- cell colouring ---------- */
function winStyle(win: number) {
  const delta = win - 50
  const strength = Math.min(Math.abs(delta) * 8, 40)
  const c = delta >= 0 ? 'var(--good)' : 'var(--bad)'
  return { color: c, background: `color-mix(in srgb, ${c} ${strength}%, transparent)` }
}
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

    <div v-if="roleCounts.length" class="chips" role="group" aria-label="Filter by role">
      <button
        type="button"
        class="chip"
        :class="{ active: !selectedRoles.length }"
        :aria-pressed="!selectedRoles.length"
        @click="selectedRoles = []"
      >All</button>
      <button
        v-for="[role, count] in roleCounts"
        :key="role"
        type="button"
        class="chip"
        :class="{ active: selectedRoles.includes(role) }"
        :aria-pressed="selectedRoles.includes(role)"
        @click="toggleRole(role)"
      >{{ role }} <span class="chip-count">{{ count }}</span></button>
    </div>

    <p v-if="loadError" class="error">Couldn't load hero data ({{ loadError }}).</p>
    <p v-else-if="!filters.currentFile" class="muted">
      No data for this combination. Run <code>uv run mlbb-stats export-all</code> in backend/.
    </p>

    <div v-if="filtered.length" class="cards">
      <template v-for="c in cards" :key="c.label">
        <button v-if="c.hero" type="button" class="card" @click="select(c.hero.id)">
          <span class="card-label">{{ c.label }}</span>
          <span class="hero">
            <img v-if="portraits[c.hero.id]" :src="portraits[c.hero.id]" :alt="c.hero.name" class="portrait" />
            <span v-else class="portrait" />
            <span class="card-hero">{{ c.hero.name }}</span>
          </span>
          <span class="card-value">{{ c.value }}</span>
        </button>
        <div v-else class="card empty">
          <span class="card-label">{{ c.label }}</span>
          <span class="muted">None in this view</span>
        </div>
      </template>
    </div>

    <v-chart
      ref="chartRef"
      class="chart"
      :option="option"
      autoresize
      @mouseover="onChartOver"
      @globalout="hoveredId = null"
      @click="onChartClick"
    />

    <table>
      <thead>
        <tr>
          <th v-for="col in ([['name', 'Hero'], ['win', 'Win %'], ['pick', 'Pick %'], ['ban', 'Ban %']] as const)"
              :key="col[0]" :aria-sort="ariaSort(col[0])">
            <button type="button" class="sort" @click="sortBy(col[0])">
              {{ col[1] }}
              <component
                :is="sortKey !== col[0] ? ArrowUpDown : sortDesc ? ArrowDown : ArrowUp"
                :size="14"
                :class="{ dim: sortKey !== col[0] }"
              />
            </button>
          </th>
        </tr>
      </thead>
      <tbody>
        <tr
          v-for="h in sorted"
          :id="`hero-row-${h.id}`"
          :key="h.id"
          :class="{ hot: hoveredId === h.id, selected: selectedId === h.id }"
          @mouseenter="highlight(h.id)"
          @mouseleave="unhighlight"
          @click="select(h.id, false)"
        >
          <td>
            <span class="hero">
              <img v-if="portraits[h.id]" :src="portraits[h.id]" :alt="h.name" class="portrait" loading="lazy" />
              <span v-else class="portrait" />
              <span>
                {{ h.name }}
                <small v-if="rolesOf(h).length" class="muted role">{{ rolesOf(h).join(' / ') }}</small>
              </span>
            </span>
          </td>
          <td><span class="win" :style="winStyle(h.win)">{{ h.win.toFixed(2) }}</span></td>
          <td>{{ h.pick.toFixed(2) }}</td>
          <td>{{ h.ban.toFixed(2) }}</td>
        </tr>
      </tbody>
    </table>
  </section>
</template>

<style scoped>
section { --good: #22c55e; --bad: #ef4444; --accent: #facc15; }

.controls { display: flex; flex-wrap: wrap; gap: 16px; align-items: center; margin-bottom: 12px; }
.controls input { width: 70px; }
.muted { opacity: 0.6; font-size: 0.9rem; }
.error { color: var(--bad); }

/* role chips */
.chips { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 16px; }
.chip {
  padding: 4px 12px; border-radius: 999px; border: 1px solid #8886;
  background: transparent; color: inherit; cursor: pointer; font: inherit; font-size: 0.9rem;
}
.chip:hover { background: #8881; }
.chip.active { background: var(--accent); border-color: var(--accent); color: #1a1a1a; font-weight: 600; }
.chip-count { opacity: 0.6; font-size: 0.8rem; margin-left: 2px; }

/* summary cards */
.cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 12px; margin-bottom: 8px; }
.card {
  display: flex; flex-direction: column; gap: 8px; align-items: flex-start; text-align: left;
  padding: 12px 14px; border-radius: 10px; border: 1px solid #8884;
  background: transparent; color: inherit; font: inherit; cursor: pointer;
}
button.card:hover { border-color: var(--accent); }
.card.empty { cursor: default; }
.card-label { font-size: 0.85rem; opacity: 0.65; }
.card-hero { font-weight: 600; }
.card-value { font-size: 1.25rem; font-weight: 700; font-variant-numeric: tabular-nums; }

.chart { height: 480px; margin: 16px 0; }

/* table */
table { width: 100%; border-collapse: collapse; font-variant-numeric: tabular-nums; }
th, td { padding: 6px 10px; text-align: right; border-bottom: 1px solid #8884; }
th:first-child, td:first-child { text-align: left; }
.sort {
  display: inline-flex; align-items: center; gap: 4px; padding: 0;
  background: none; border: 0; color: inherit; font: inherit; font-weight: 600; cursor: pointer;
}
.sort:focus-visible, .chip:focus-visible, .card:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.dim { opacity: 0.35; }
tbody tr { cursor: pointer; }
tbody tr.hot { background: #8882; }
tbody tr.selected { background: color-mix(in srgb, var(--accent) 18%, transparent); box-shadow: inset 3px 0 0 var(--accent); }
.win { display: inline-block; min-width: 58px; padding: 2px 8px; border-radius: 6px; font-weight: 600; }
.role { display: block; font-size: 0.75rem; }

.hero { display: inline-flex; align-items: center; gap: 10px; }
.portrait { width: 32px; height: 32px; border-radius: 6px; object-fit: cover; background: #8882; flex: none; }
</style>