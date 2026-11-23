<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { TabsContent, TabsList, TabsRoot, TabsTrigger } from 'reka-ui'
import DataTable from '../components/DataTable.vue'
import type { Cell, Column } from '../components/table'
import { useLoad } from '../composables/useLoad'
import { usePref } from '../composables/usePref'
import { getProStats } from '../data/api'
import { LEAGUE_IDS, LEAGUE_LABELS, type LeagueId } from '../data/constants'
import type { ProHero, ProPlayerHero, ProTeamHero } from '../data/schemas'

const tabIds = ['heroes', 'teams', 'players'] as const
type TabId = (typeof tabIds)[number]
const tabs: { value: TabId; label: string }[] = [
  { value: 'heroes', label: 'Heroes' },
  { value: 'teams', label: 'Teams' },
  { value: 'players', label: 'Players' },
]

const league = usePref<LeagueId>('pro.league', 'id', LEAGUE_IDS)
const tab = usePref<TabId>('pro.tab', 'heroes', tabIds)
const search = ref('')
const teamPick = ref('')
const playerTeam = ref('') // '' means all teams

const { data, error, loading } = useLoad((signal) => getProStats(league.value, signal))

watch(league, () => {
  search.value = ''
  teamPick.value = ''
  playerTeam.value = ''
})

const query = computed(() => search.value.trim().toLowerCase())
const teamName = (team: string | null) => team ?? 'Unknown'

const heroRows = computed(() =>
  (data.value?.heroes ?? []).filter(
    (h) => !query.value || (h.hero ?? '').toLowerCase().includes(query.value),
  ),
)

const teamNames = computed(() =>
  [...new Set((data.value?.team_heroes ?? []).map((r) => teamName(r.team)))].sort((a, b) =>
    a.localeCompare(b),
  ),
)
const activeTeam = computed(() =>
  teamNames.value.includes(teamPick.value) ? teamPick.value : (teamNames.value[0] ?? ''),
)
const teamRows = computed(() =>
  (data.value?.team_heroes ?? []).filter((r) => teamName(r.team) === activeTeam.value),
)

const playerRows = computed(() =>
  (data.value?.player_heroes ?? []).filter(
    (r) =>
      (!playerTeam.value || teamName(r.team) === playerTeam.value) &&
      (!query.value ||
        (r.player ?? '').toLowerCase().includes(query.value) ||
        (r.hero ?? '').toLowerCase().includes(query.value)),
  ),
)

const pct = (value: Cell) => (typeof value === 'number' ? value.toFixed(1) : '')
const winPct = (r: { wins: number; games: number }) => (r.games ? (100 * r.wins) / r.games : 0)
// Win rates from a handful of games say very little, so dim them.
const noisy = (r: { games: number }) => (r.games < 10 ? 'text-neutral-500' : '')

const heroColumns: Column<ProHero>[] = [
  { key: 'hero', label: 'Hero', value: (r) => r.hero },
  { key: 'games', label: 'Games', numeric: true, value: (r) => r.games },
  { key: 'wins', label: 'Wins', numeric: true, value: (r) => r.wins },
  { key: 'win_rate', label: 'Win %', numeric: true, value: (r) => r.win_rate, format: pct, class: noisy },
  { key: 'pick_rate', label: 'Pick %', numeric: true, value: (r) => r.pick_rate, format: pct },
]

const teamColumns: Column<ProTeamHero>[] = [
  { key: 'hero', label: 'Hero', value: (r) => r.hero },
  { key: 'games', label: 'Games', numeric: true, value: (r) => r.games },
  { key: 'wins', label: 'Wins', numeric: true, value: (r) => r.wins },
  { key: 'win', label: 'Win %', numeric: true, value: winPct, format: pct, class: noisy },
]

const playerColumns: Column<ProPlayerHero>[] = [
  { key: 'player', label: 'Player', value: (r) => r.player },
  { key: 'team', label: 'Team', value: (r) => r.team },
  { key: 'hero', label: 'Hero', value: (r) => r.hero },
  { key: 'games', label: 'Games', numeric: true, value: (r) => r.games },
  { key: 'wins', label: 'Wins', numeric: true, value: (r) => r.wins },
  { key: 'win', label: 'Win %', numeric: true, value: winPct, format: pct, class: noisy },
]

const field =
  'rounded border border-neutral-700 bg-neutral-900 px-2 py-1 text-sm text-neutral-100'
</script>

<template>
  <section>
    <div class="flex flex-wrap items-center gap-4">
      <h1 class="text-xl font-semibold">Pro play</h1>
      <select v-model="league" :class="field" aria-label="League">
        <option v-for="id in LEAGUE_IDS" :key="id" :value="id">{{ LEAGUE_LABELS[id] }}</option>
      </select>
      <span v-if="data" class="text-sm text-neutral-400">
        {{ data.matches }} matches &middot; {{ data.games }} games
      </span>
    </div>

    <p
      v-if="error"
      class="mt-4 rounded border border-red-900 bg-red-950/50 px-3 py-2 text-sm text-red-200"
    >
      {{ error }}
    </p>
    <p v-else-if="loading && !data" class="mt-4 text-sm text-neutral-400">Loading...</p>

    <div v-else-if="data" class="mt-4" :class="{ 'opacity-50': loading }">
      <p class="mb-3 text-sm text-neutral-500">
        Win rates are noisy: even 50 games is roughly &plusmn;14 points. Rows with under 10 games are dimmed.
      </p>

      <TabsRoot v-model="tab">
        <TabsList class="flex gap-1 border-b border-neutral-800">
          <TabsTrigger
            v-for="t in tabs"
            :key="t.value"
            :value="t.value"
            class="border-b-2 border-transparent px-4 py-2 text-sm text-neutral-400 hover:text-neutral-100 data-[state=active]:border-sky-400 data-[state=active]:text-neutral-100"
          >
            {{ t.label }}
          </TabsTrigger>
        </TabsList>

        <TabsContent value="heroes" class="pt-4">
          <input v-model="search" type="search" placeholder="Search heroes" :class="[field, 'mb-3']" />
          <DataTable
            :rows="heroRows"
            :columns="heroColumns"
            :row-key="(r) => r.hero_key ?? r.hero ?? ''"
            initial-sort="games"
            empty-text="No heroes match."
          />
        </TabsContent>

        <TabsContent value="teams" class="pt-4">
          <select
            :value="activeTeam"
            :class="[field, 'mb-3']"
            aria-label="Team"
            @change="teamPick = ($event.target as HTMLSelectElement).value"
          >
            <option v-for="name in teamNames" :key="name" :value="name">{{ name }}</option>
          </select>
          <DataTable
            :rows="teamRows"
            :columns="teamColumns"
            :row-key="(r) => `${r.team}|${r.hero_key}`"
            initial-sort="games"
            empty-text="No data for this team."
          />
        </TabsContent>

        <TabsContent value="players" class="pt-4">
          <div class="mb-3 flex flex-wrap gap-3">
            <input v-model="search" type="search" placeholder="Search players or heroes" :class="field" />
            <select v-model="playerTeam" :class="field" aria-label="Team">
              <option value="">All teams</option>
              <option v-for="name in teamNames" :key="name" :value="name">{{ name }}</option>
            </select>
          </div>
          <DataTable
            :rows="playerRows"
            :columns="playerColumns"
            :row-key="(r) => `${r.team}|${r.player}|${r.hero_key}`"
            initial-sort="games"
            empty-text="No players match."
          />
        </TabsContent>
      </TabsRoot>
    </div>
  </section>
</template>