<script setup lang="ts" generic="T extends object">
import { computed, ref, watch } from 'vue'
import type { Cell, Column } from './table'

const props = withDefaults(
  defineProps<{
    rows: T[]
    columns: Column<T>[]
    rowKey: (row: T, index: number) => string | number
    initialSort?: string
    initialDesc?: boolean
    limit?: number
    emptyText?: string
  }>(),
  { initialSort: undefined, initialDesc: true, limit: 100, emptyText: 'No rows.' },
)

const sortKey = ref(props.initialSort ?? props.columns[0]?.key ?? '')
const sortDesc = ref(props.initialDesc)
const shown = ref(props.limit)

watch(
  () => props.rows,
  () => {
    shown.value = props.limit
  },
)

function raw(row: T, col: Column<T>): Cell {
  if (col.value) return col.value(row)
  const value = (row as Record<string, unknown>)[col.key]
  return typeof value === 'string' || typeof value === 'number' ? value : null
}

function cell(row: T, col: Column<T>): string {
  const value = raw(row, col)
  if (col.format) return col.format(value, row)
  return value === null ? '' : String(value)
}

const sorted = computed(() => {
  const col = props.columns.find((c) => c.key === sortKey.value)
  if (!col) return props.rows
  const dir = sortDesc.value ? -1 : 1
  return [...props.rows].sort((a, b) => {
    const x = raw(a, col)
    const y = raw(b, col)
    if (x === y) return 0
    if (x === null) return 1 // empty values last, in either direction
    if (y === null) return -1
    if (typeof x === 'number' && typeof y === 'number') return (x - y) * dir
    return String(x).localeCompare(String(y)) * dir
  })
})

const visible = computed(() => sorted.value.slice(0, shown.value))

function sortBy(key: string) {
  if (sortKey.value === key) {
    sortDesc.value = !sortDesc.value
    return
  }
  sortKey.value = key
  sortDesc.value = !!props.columns.find((c) => c.key === key)?.numeric
}

function ariaSort(key: string) {
  if (sortKey.value !== key) return 'none'
  return sortDesc.value ? 'descending' : 'ascending'
}
</script>

<template>
  <div>
    <div class="overflow-x-auto rounded-lg border border-neutral-800">
      <table class="w-full text-sm">
        <thead class="bg-neutral-900 text-neutral-400">
          <tr>
            <th
              v-for="col in columns"
              :key="col.key"
              scope="col"
              :aria-sort="ariaSort(col.key)"
              class="px-3 py-2 font-medium"
              :class="col.numeric ? 'text-right' : 'text-left'"
            >
              <button type="button" class="hover:text-neutral-100" @click="sortBy(col.key)">
                {{ col.label }}
                <span v-if="sortKey === col.key" aria-hidden="true">{{ sortDesc ? '↓' : '↑' }}</span>
              </button>
            </th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(row, i) in visible" :key="rowKey(row, i)" class="border-t border-neutral-800/70">
            <td
              v-for="col in columns"
              :key="col.key"
              class="px-3 py-1.5"
              :class="[col.numeric ? 'text-right tabular-nums' : 'text-left', col.class?.(row)]"
            >
              {{ cell(row, col) }}
            </td>
          </tr>
          <tr v-if="!visible.length">
            <td :colspan="columns.length" class="px-3 py-6 text-center text-neutral-500">
              {{ emptyText }}
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <div
      v-if="sorted.length > visible.length"
      class="mt-2 flex items-center gap-3 text-sm text-neutral-400"
    >
      <span>Showing {{ visible.length }} of {{ sorted.length }}</span>
      <button
        type="button"
        class="rounded border border-neutral-700 px-2 py-0.5 hover:text-neutral-100"
        @click="shown += limit"
      >
        Show more
      </button>
    </div>
  </div>
</template>