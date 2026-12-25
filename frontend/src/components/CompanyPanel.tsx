import { useCompany, useUpdateCompany, type Application } from '../api/queries'
import { OUTCOME } from '../lib/labels'
import { Badge, HistoryBadge } from './Badges'
import { CompanyLinks, Ext, FollowButton, JobLink, Loading } from './Bits'

export function AppItem({ a }: { a: Application }) {
  const [tone, txt] = OUTCOME[a.outcome ?? ''] ?? ['warn', a.outcome || 'applied']
  return (
    <li>
      <Badge tone={tone}>{txt}</Badge>
      <div className="grow">
        {a.role || <span className="muted">(role not recorded)</span>}
        {a.company && <span className="muted small"> · {a.company}</span>}
        <div className="why">
          applied {a.applied_on || '—'}
          {a.decided_on ? ` · decision ${a.decided_on}` : ''}
          {a.days_to_decision !== null && a.days_to_decision !== undefined ? ` (${a.days_to_decision} d)` : ''}
          {a.decision ? ` · “${a.decision}”` : ''}
        </div>
      </div>
      <Ext href={a.url} className="small">posting ↗</Ext>
    </li>
  )
}

export function CompanyPanel({ id }: { id: number }) {
  const q = useCompany(id)
  const update = useUpdateCompany()
  if (!q.data) return <Loading error={q.error} />
  const c = q.data
  const matches = c.postings.filter((p) => p.verdict === 'match')
  return (
    <div>
      <div className="muted small">{c.industry ?? ''}{c.employer_type ? ` · ${c.employer_type}` : ''}</div>
      <h1><FollowButton id={c.id} followed={c.followed} /> {c.name}</h1>
      <div className="links"><CompanyLinks c={c} /></div>
      {!!c.applied_before && (
        <p>{c.history ? <HistoryBadge r={c} /> : <Badge tone="warn">applied before</Badge>} {c.applications.length} application(s) in your spreadsheet</p>
      )}
      <textarea placeholder="Notes about this company…" defaultValue={c.note ?? ''} aria-label="Notes about this company"
        onBlur={(e) => e.target.value !== (c.note ?? '') && update.mutate({ id, note: e.target.value })} />
      <h3>What they ask for</h3>
      {c.skills.length ? (
        <div>{c.skills.map((x) => <span key={x.skill} className={`chip ${x.have ? 'have' : 'gap'}`} title={`${x.n} posting(s)`}>{x.label} · {x.n}</span>)}</div>
      ) : <p className="muted">No descriptions stored yet.</p>}
      <h3>Matching roles ({matches.length})</h3>
      <ul className="list">
        {matches.map((p) => (
          <li key={p.id}>
            <span className="score">{p.score === null || p.score === undefined ? '—' : Math.round(p.score)}</span>
            <div className="grow">
              <JobLink id={p.id}>{p.title}</JobLink>
              <div className="why">{p.location ?? ''} · first seen {p.first_seen}{p.closed_at ? ` · closed ${p.closed_at}` : ''}{p.user_state ? ` · ${p.user_state}` : ''}</div>
            </div>
            <Ext href={p.url}>↗</Ext>
          </li>
        ))}
      </ul>
      {c.applications.length > 0 && (<><h3>Your applications</h3><ul className="list">{c.applications.map((a, i) => <AppItem key={i} a={a} />)}</ul></>)}
      <p className="muted small">{c.postings.length - matches.length} other posting(s) from this company were triaged and filtered out.</p>
    </div>
  )
}
