<script setup lang="ts">
import { RouterLink, RouterView } from 'vue-router'
import { useLoad } from './composables/useLoad'
import { getHealth } from './data/api'

const links = [
  { to: '/', label: 'Meta' },
  { to: '/draft', label: 'Draft' },
  { to: '/synergy', label: 'Synergy' },
  { to: '/pro', label: 'Pro' },
]

const { error: backendError } = useLoad((signal) => getHealth(signal))
</script>

<template>
  <div class="mx-auto max-w-6xl px-6">
    <header class="flex items-center gap-8 border-b border-neutral-800 py-4">
      <strong class="text-lg">DraftRoom</strong>
      <nav class="flex gap-5 text-sm">
        <RouterLink
          v-for="l in links"
          :key="l.to"
          :to="l.to"
          class="text-neutral-400 hover:text-neutral-100 aria-[current=page]:font-semibold aria-[current=page]:text-neutral-100"
        >
          {{ l.label }}
        </RouterLink>
      </nav>
    </header>

    <p
      v-if="backendError"
      class="mt-4 rounded border border-red-900 bg-red-950/50 px-3 py-2 text-sm text-red-200"
    >
      {{ backendError }}
    </p>

    <main class="py-6">
      <RouterView />
    </main>

    <footer class="py-6 text-xs text-neutral-500">
      Data: Rone Arena API. Game data &copy; Moonton. Unofficial, internal tool.
    </footer>
  </div>
</template>