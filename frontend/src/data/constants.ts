export const DAYS = ['1', '3', '7', '15', '30'] as const
export const RANKS = ['all', 'epic', 'legend', 'mythic', 'honor', 'glory'] as const

// Leagues that have match details (and so pro stats) in the backend.
export const LEAGUE_IDS = ['id', 'my'] as const
export type LeagueId = (typeof LEAGUE_IDS)[number]
export const LEAGUE_LABELS: Record<LeagueId, string> = { id: 'MPL ID', my: 'MPL MY' }