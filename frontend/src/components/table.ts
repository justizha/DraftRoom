export type Cell = string | number | null

export interface Column<R> {
  key: string
  label: string
  numeric?: boolean
  value?: (row: R) => Cell
  format?: (value: Cell, row: R) => string
  class?: (row: R) => string
}