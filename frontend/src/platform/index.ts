const PREFIX = 'draftroom:'

/** Small UI preferences only. Anything valuable (saved drafts) lives in the backend. */
export const kv = {
  get<T>(key: string, fallback: T): T {
    try {
      const raw = localStorage.getItem(PREFIX + key)
      return raw === null ? fallback : (JSON.parse(raw) as T)
    } catch {
      return fallback
    }
  },
  set(key: string, value: unknown): void {
    try {
      localStorage.setItem(PREFIX + key, JSON.stringify(value))
    } catch {
      // storage unavailable or full: preferences just won't persist
    }
  },
  remove(key: string): void {
    try {
      localStorage.removeItem(PREFIX + key)
    } catch {
      // nothing to do
    }
  },
}

/** Open a web link in the user's browser. Anything that isn't http(s) is ignored. */
export function openLink(url: string): void {
  let parsed: URL
  try {
    parsed = new URL(url)
  } catch {
    return
  }
  if (parsed.protocol !== 'https:' && parsed.protocol !== 'http:') return
  window.open(parsed.href, '_blank', 'noopener,noreferrer')
}

/** Hand the user a file (Excel, PDF, PNG, ...). Today: a browser download. */
export async function saveFile(
  name: string,
  data: Blob | string,
  mime = 'application/octet-stream',
): Promise<void> {
  const blob = typeof data === 'string' ? new Blob([data], { type: mime }) : data
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = name
  document.body.appendChild(link)
  link.click()
  link.remove()
  setTimeout(() => URL.revokeObjectURL(url), 10_000)
}