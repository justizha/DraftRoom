import { z } from 'zod'

const meta = {
  fetched_at: z.string(),
  params: z.record(z.string(), z.string()),
  skipped: z.array(z.union([z.string(), z.number()])),
}

export const healthSchema = z.object({ status: z.string(), snapshots: z.number() })

export const heroRankSchema = z.object({
  ...meta,
  heroes: z.array(
    z.object({
      id: z.number(),
      name: z.string(),
      pick: z.number(),
      win: z.number(),
      ban: z.number(),
    }),
  ),
})

export const heroListSchema = z.object({
  ...meta,
  heroes: z.array(
    z.object({
      id: z.number(),
      name: z.string(),
      head: z.string().nullable(),
      smallmap: z.string().nullable(),
      roles: z.array(z.string()),
      lanes: z.array(z.string()),
    }),
  ),
  missing_roles: z.array(z.string()),
  missing_lanes: z.array(z.string()),
})

const proHero = z.object({
  hero_key: z.string().nullable(),
  hero: z.string().nullable(),
  games: z.number(),
  wins: z.number(),
  win_rate: z.number(),
  pick_rate: z.number(),
})

const proTeamHero = z.object({
  team: z.string().nullable(),
  hero_key: z.string().nullable(),
  hero: z.string().nullable(),
  games: z.number(),
  wins: z.number(),
})

const proPlayerHero = z.object({
  team: z.string().nullable(),
  player: z.string().nullable(),
  hero_key: z.string().nullable(),
  hero: z.string().nullable(),
  games: z.number(),
  wins: z.number(),
})

export const proStatsSchema = z.object({
  league: z.string(),
  matches: z.number(),
  games: z.number(),
  heroes: z.array(proHero),
  team_heroes: z.array(proTeamHero),
  player_heroes: z.array(proPlayerHero),
})

export type HeroRank = z.infer<typeof heroRankSchema>
export type HeroList = z.infer<typeof heroListSchema>
export type ProStats = z.infer<typeof proStatsSchema>
export type ProHero = z.infer<typeof proHero>
export type ProTeamHero = z.infer<typeof proTeamHero>
export type ProPlayerHero = z.infer<typeof proPlayerHero>