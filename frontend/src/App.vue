<script setup lang="ts">
import { RouterLink, RouterView } from 'vue-router'

const links = [
  { to: '/', label: 'Meta' },
  { to: '/draft', label: 'Draft' },
  { to: '/synergy', label: 'Synergy' },
  { to: '/pro', label: 'Pro' },
]
</script>

<template>
  <div class="shell">
    <header>
      <strong class="brand">DraftRoom</strong>
      <nav>
        <RouterLink v-for="l in links" :key="l.to" :to="l.to">{{ l.label }}</RouterLink>
      </nav>
    </header>
    <main>
      <RouterView />
    </main>
    <footer class="muted">
      Data: Rone Arena API. Game data &copy; Moonton. Unofficial, internal tool.
    </footer>
  </div>
</template>

<style scoped>
.shell { max-width: 1100px; margin: 0 auto; padding: 0 24px; }
header { display: flex; align-items: center; gap: 32px; padding: 16px 0; border-bottom: 1px solid #8884; }
.brand { font-size: 1.2rem; }
nav { display: flex; gap: 20px; }
nav a { text-decoration: none; opacity: 0.65; }
nav a.router-link-exact-active { opacity: 1; font-weight: 600; }
main { padding: 24px 0; }
footer { padding: 24px 0; font-size: 0.8rem; }
.muted { opacity: 0.6; }
</style>