import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { kv, openLink, saveFile } from './index'

beforeEach(() => localStorage.clear())
afterEach(() => {
  vi.restoreAllMocks()
  vi.useRealTimers()
})

describe('kv', () => {
  it('returns the fallback when nothing is stored', () => {
    expect(kv.get('missing', 'fallback')).toBe('fallback')
  })

  it('round-trips values', () => {
    kv.set('prefs', { league: 'id' })
    expect(kv.get('prefs', null)).toEqual({ league: 'id' })
  })

  it('returns the fallback for a corrupt value', () => {
    localStorage.setItem('draftroom:prefs', '{not json')
    expect(kv.get('prefs', 'fallback')).toBe('fallback')
  })

  it('removes values', () => {
    kv.set('a', 1)
    kv.remove('a')
    expect(kv.get('a', 'gone')).toBe('gone')
  })
})

describe('openLink', () => {
  it('opens http and https links in a new window without opener access', () => {
    const open = vi.spyOn(window, 'open').mockReturnValue(null)
    openLink('https://example.com/replay?id=1')
    expect(open).toHaveBeenCalledWith('https://example.com/replay?id=1', '_blank', 'noopener,noreferrer')
  })

  it.each(['javascript:alert(1)', 'file:///c:/secret.txt', 'not a url', ''])(
    'ignores %j',
    (url) => {
      const open = vi.spyOn(window, 'open').mockReturnValue(null)
      openLink(url)
      expect(open).not.toHaveBeenCalled()
    },
  )
})

describe('saveFile', () => {
  it('downloads through a temporary link and cleans up', async () => {
    vi.useFakeTimers()
    const created = vi.fn((_blob: Blob) => 'blob:fake')
    const revoked = vi.fn()
    URL.createObjectURL = created
    URL.revokeObjectURL = revoked
    let link: HTMLAnchorElement | undefined
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (
      this: HTMLAnchorElement,
    ) {
      link = this
    })

    await saveFile('report.csv', 'a,b', 'text/csv')

    expect(link?.download).toBe('report.csv')
    expect(created.mock.calls[0]?.[0].type).toBe('text/csv')
    vi.advanceTimersByTime(10_000)
    expect(revoked).toHaveBeenCalledWith('blob:fake')
  })
})