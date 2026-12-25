import type { ReactNode } from 'react'
import type { JobRow } from '../api/queries'
import { pct } from '../lib/format'
import { ACCESS_TONE, AI, OUTCOME, SHAPE, employerOf, type Tone } from '../lib/labels'
import { useMeta, useValueLabel } from '../lib/meta'

export const Badge = ({ tone = 'plain', title, children }: { tone?: Tone; title?: string; children: ReactNode }) => (
  <span className={`b ${tone}`} title={title}>{children}</span>
)

type HistoryLike = { history?: string | null; history_on?: string | null }

/** Your outcome at this company, from the spreadsheet. */
export function HistoryBadge({ r }: { r: HistoryLike }) {
  if (!r.history) return null
  const [tone, txt] = OUTCOME[r.history] ?? ['warn', r.history]
  return (
    <Badge tone={tone} title={`Your last application at this company${r.history_on ? ' · ' + r.history_on : ''} (from your spreadsheet)`}>
      {txt}{r.history_on ? ` · ${r.history_on.slice(0, 7)}` : ''}
    </Badge>
  )
}

export function AccessBadge({ access }: { access?: string | null }) {
  const meta = useMeta()
  if (!access) return null
  return (
    <Badge tone={ACCESS_TONE[access] ?? 'plain'} title={`Can you do this job living in ${meta.home_name}?`}>
      {meta.access_labels[access] ?? access}
    </Badge>
  )
}

export function EmployerBadge({ type, industry }: { type?: string | null; industry?: string | null }) {
  const [tone, txt] = employerOf(type)
  return (
    <Badge tone={tone} title={industry ? `LinkedIn industry: ${industry}` : "From the ad's wording and the company name"}>
      {txt}
    </Badge>
  )
}

export function AiBadge({ verdict, score, summary, short }: {
  verdict?: string | null; score?: number | null; summary?: string | null; short?: boolean
}) {
  if (!verdict) return short ? <span className="muted small">—</span> : null
  const [tone, txt] = AI[verdict] ?? ['plain', verdict]
  return (
    <Badge tone={tone} title={summary ?? ''}>
      {short ? `${verdict} ${score ?? ''}` : `${txt}${score !== null && score !== undefined ? ' · ' + score : ''}`}
    </Badge>
  )
}

/** The small badges under a job title: competition, re-posts, link check, history, follow. */
export function JobBadges({ r }: { r: JobRow }) {
  const n = r.applicants_n
  const valueLabel = useValueLabel()
  return (
    <>
      {n !== null && n !== undefined && n <= 25 && <Badge tone="good" title={r.applicants ?? ''}>few applicants</Badge>}
      {n !== null && n !== undefined && n > 25 && n <= 50 && <Badge tone="good" title={r.applicants ?? ''}>low competition</Badge>}
      {(r.dup_count ?? 0) > 0 && (
        <Badge tone="info" title="The same ad was found from other companies (agencies re-posting it). Details in the side panel.">
          {r.dup_primary === 0 ? `re-post · ${(r.dup_count ?? 0) + 1} posters` : `also posted by ${r.dup_count}`}
        </Badge>
      )}
      {r.link_status === 'OK' ? (
        <Badge title="Link verified against the live posting">✓ verified</Badge>
      ) : r.link_status === 'CLOSED' ? (
        <Badge tone="bad">closed</Badge>
      ) : r.verdict === 'match' ? (
        <Badge tone="warn" title="Not yet checked against the live posting">unverified</Badge>
      ) : null}
      {r.careers_url && <Badge tone="info" title="Full text from the company's careers page">careers page</Badge>}
      {r.shape && r.shape !== 'application' && <Badge>{SHAPE[r.shape] ?? r.shape}</Badge>}
      {(r.flags ?? '').split(',').filter(Boolean).map((t) => (
        <Badge key={t} tone="bad" title="Values tag — hidden by default">⚑ {valueLabel(t)}</Badge>
      ))}
      {r.history ? <HistoryBadge r={r} /> : r.applied_before ? <Badge tone="warn">applied before</Badge> : null}
      {!!r.followed && <Badge tone="info">★ followed</Badge>}
    </>
  )
}

export function Meter({ x }: { x?: number | null }) {
  if (x === null || x === undefined) return <span className="muted">—</span>
  return (
    <span title={`${pct(x)} of the required skills are on your profile`}>
      <span className="meter"><i style={{ width: `${Math.round(x * 100)}%` }} /></span>
      {pct(x)}
    </span>
  )
}
