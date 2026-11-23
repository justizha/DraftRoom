import type { z } from 'zod'
import { API_URL } from '../config'
import { healthSchema, heroListSchema, heroRankSchema, proStatsSchema } from './schemas'

export class ApiError extends Error {
  readonly kind: 'network' | 'http' | 'shape'
  readonly status: number

  constructor(kind: 'network' | 'http' | 'shape', message: string, status = 0) {
    super(message)
    this.name = 'ApiError'
    this.kind = kind
    this.status = status
  }
}

function describeDetail(detail: unknown): string {
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail
      .map((item) =>
        item && typeof item === 'object' && 'msg' in item
          ? String((item as { msg: unknown }).msg)
          : JSON.stringify(item),
      )
      .join('; ')
  }
  return JSON.stringify(detail)
}

async function request<S extends z.ZodType>(
  path: string,
  schema: S,
  init: RequestInit = {},
): Promise<z.infer<S>> {
  let response: Response
  try {
    response = await fetch(API_URL + path, init)
  } catch (error) {
    // A cancelled request is not a failure: pass it through so callers can ignore it.
    if ((error as { name?: string })?.name === 'AbortError') throw error
    throw new ApiError(
      'network',
      `Cannot reach the DraftRoom backend at ${API_URL}. Is "uv run mlbb-stats serve" running?`,
    )
  }

  if (!response.ok) {
    let detail = response.statusText
    try {
      const body = await response.json()
      if (body && typeof body === 'object' && 'detail' in body) {
        detail = describeDetail((body as { detail: unknown }).detail)
      }
    } catch {
      // the body wasn't JSON: keep the status text
    }
    throw new ApiError('http', detail || `Request failed (${response.status})`, response.status)
  }

  let json: unknown
  try {
    json = await response.json()
  } catch {
    throw new ApiError('shape', `The backend answered ${path} with something that isn't JSON.`)
  }
  const parsed = schema.safeParse(json)
  if (!parsed.success) {
    console.error(`Unexpected response from ${path}`, parsed.error.issues)
    throw new ApiError('shape', `The backend answered ${path} in an unexpected format.`)
  }
  return parsed.data
}

const query = (params: Record<string, string>) => new URLSearchParams(params).toString()

export const getHealth = (signal?: AbortSignal) =>
  request('/api/health', healthSchema, { signal })

export const getHeroRank = (days: string, rank: string, signal?: AbortSignal) =>
  request(`/api/hero-rank?${query({ days, rank })}`, heroRankSchema, { signal })

export const getHeroes = (signal?: AbortSignal) =>
  request('/api/heroes', heroListSchema, { signal })

export const getProStats = (league: string, signal?: AbortSignal) =>
  request(`/api/esports/${encodeURIComponent(league)}/pro-stats`, proStatsSchema, { signal })