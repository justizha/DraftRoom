import { createRouter, createWebHashHistory } from 'vue-router'

export default createRouter({
    history: createWebHashHistory(),
  routes: [
    { path: '/', name: 'meta', component: () => import('../pages/MetaPage.vue'), meta: { title: 'Meta' } },
    { path: '/draft', name: 'draft', component: () => import('../pages/DraftPage.vue'), meta: { title: 'Draft' } },
    { path: '/synergy', name: 'synergy', component: () => import('../pages/SynergyPage.vue'), meta: { title: 'Synergy' } },
    { path: '/pro', name: 'pro', component: () => import('../pages/ProPage.vue'), meta: { title: 'Pro' } },
    { path: '/:pathMatch(.*)*', name: 'not-found', component: () => import('../pages/NotFoundPage.vue') },
  ],
})