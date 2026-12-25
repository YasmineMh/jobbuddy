export const pct = (x: number | null | undefined) =>
  x === null || x === undefined ? '—' : `${Math.round(x * 100)}%`

export const fmt = (n: number | null | undefined) =>
  n === null || n === undefined ? '—' : Number(n).toLocaleString()

/** "today", "yesterday", "5d ago", or the date when older than a month. */
export function ago(d: string | null | undefined): string {
  if (!d) return '—'
  const days = Math.round((Date.now() - new Date(`${d.slice(0, 10)}T00:00:00`).getTime()) / 864e5)
  if (days <= 0) return 'today'
  if (days === 1) return 'yesterday'
  return days < 31 ? `${days}d ago` : d.slice(0, 10)
}

/** Only http(s) links from stored data are ever rendered as links. */
export const safeUrl = (u: string | null | undefined): string | null =>
  typeof u === 'string' && /^https?:\/\//i.test(u) ? u : null

export const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? '' : 's'}`
