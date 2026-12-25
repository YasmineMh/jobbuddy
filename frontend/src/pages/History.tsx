import { useState } from 'react'
import { useHistory } from '../api/queries'
import { Badge } from '../components/Badges'
import { BarList, ColumnChart, TableView } from '../components/Charts'
import { CompanyLink, Ext, Loading, Select, Tile } from '../components/Bits'
import { useDrawer } from '../lib/drawer'
import { fmt, pct } from '../lib/format'
import { OUTCOME } from '../lib/labels'

const ORDER = ['offer', 'interviewed', 'rejected', 'applied']
const COLOUR: Record<string, string> = { offer: 'var(--good)', interviewed: 'var(--warn)', rejected: 'var(--bad)', applied: 'var(--text-secondary)' }

export function History() {
  const q = useHistory()
  const drawer = useDrawer()
  const [outcome, setOutcome] = useState('')
  const [search, setSearch] = useState('')
  if (!q.data) return <Loading error={q.error} />
  const { summary: S, months: allMonths, hiring_again, rows: apps } = q.data
  const label = (o: string) => S.labels[o] ?? o
  const months = allMonths.slice(-24) as Record<string, number | string>[]
  const s = search.toLowerCase()
  const rows = apps.filter((a) => (!outcome || a.outcome === outcome) && (!s || `${a.company} ${a.role}`.toLowerCase().includes(s)))

  return (
    <>
      <h1>My application history</h1>
      <p className="sub">
        Read from the spreadsheet named in your profile: by the colour of the company cell (red = rejected, orange = interviewed then not hired, green = offer, none = no answer), or an outcome column.
        {' '}Edit the spreadsheet and this page picks it up on the next load. {S.first ? `${S.first} → ${S.last}` : ''}
      </p>
      <div className="tiles">
        <Tile k="Applications" v={fmt(S.applications)} d={`${fmt(S.companies)} companies`} />
        <Tile k="Got an answer" v={pct(S.answered)} d="rejected, interviewed or offer" />
        <Tile k="Reached interviews" v={pct(S.interview_rate)} d={`${(S.outcomes.interviewed ?? 0) + (S.outcomes.offer ?? 0)} processes`} />
        <Tile k="Offers" v={fmt(S.outcomes.offer)} d="green rows" />
        <Tile k="Median wait for a no" v={S.median_days_to_rejection == null ? '—' : `${S.median_days_to_rejection} d`} d="application → rejection date" />
      </div>
      <div className="grid">
        <div className="card span-4">
          <h2>Outcomes</h2>
          <BarList labelW={150} data={ORDER.map((o) => ({
            label: label(o), value: S.outcomes[o] ?? 0, color: COLOUR[o],
            tip: <><b>{label(o)}</b><br />{fmt(S.outcomes[o])} applications ({pct((S.outcomes[o] ?? 0) / Math.max(1, S.applications))})</>,
            onClick: () => setOutcome(o),
          }))} />
          <TableView cols={['Outcome', 'Applications']} rows={ORDER.map((o) => [label(o), S.outcomes[o] ?? 0])} />
        </div>
        <div className="card span-8">
          <div className="card-head"><h2>Applications per month</h2><span className="muted small">last 24 months with data · hover for outcomes</span></div>
          <ColumnChart data={months.map((m) => ({
            label: String(m.month).slice(2), value: Number(m.n),
            tip: <><b>{m.month}</b><br />{m.n} applications{ORDER.map((o) => <span key={o}><br />{label(o)}: {m[o]}</span>)}</>,
          }))} />
          <TableView cols={['Month', 'Applications', ...ORDER.map(label)]}
            rows={(allMonths as Record<string, number | string>[]).map((m) => [m.month, m.n, ...ORDER.map((o) => m[o])])} />
        </div>
        {hiring_again.length > 0 && (
          <div className="card span-12">
            <div className="card-head">
              <h2>Companies you applied to that are hiring for you now</h2>
              <span className="muted small">open matching roles seen in the last 45 days · ↻ = last answer more than 6 months ago</span>
            </div>
            <ul className="list">
              {hiring_again.slice(0, 16).map((x) => (
                <li key={x.company_id}>
                  <span className="score">{x.open_now}</span>
                  <div className="grow">
                    <CompanyLink id={x.company_id}>{x.company}</CompanyLink>{x.stale ? ' ↻' : ''}
                    <div className="why">{x.open_now} open matching role{x.open_now > 1 ? 's' : ''} · your last application: {(OUTCOME[x.outcome ?? ''] ?? ['', x.outcome])[1]}{x.last ? ` (${x.last})` : ''}</div>
                  </div>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
      <h3>All applications</h3>
      <div className="filters">
        <input type="search" placeholder="Search company or role…" aria-label="Search applications" value={search} onChange={(e) => setSearch(e.target.value)} />
        <Select label="Outcome" value={outcome} onChange={setOutcome} options={[['', 'All outcomes'], ...ORDER.map((o): [string, string] => [o, label(o)])]} />
        <span className="count">{fmt(rows.length)} applications</span>
      </div>
      <div className="table-wrap">
        <table className="data">
          <thead><tr>{['Company', 'Role', 'Applied', 'Outcome', 'Decision', 'Days', 'Hiring now', ''].map((x, i) => <th key={i} className={x === 'Days' || x === 'Hiring now' ? 'num' : undefined}>{x}</th>)}</tr></thead>
          <tbody>
            {rows.slice(0, 400).map((a) => {
              const [tone, txt] = OUTCOME[a.outcome ?? ''] ?? ['warn', a.outcome ?? '']
              const cid = a.company_id
              return (
                <tr key={a.id} className={cid ? 'row' : ''} onClick={(e) => cid && !(e.target as HTMLElement).closest('a,button') && drawer.openCompany(cid)}>
                  <td><div className="role">{a.company}</div></td>
                  <td className="small">{a.role || '—'}</td>
                  <td>{a.applied_on || '—'}</td>
                  <td><Badge tone={tone}>{txt}</Badge></td>
                  <td className="small">{a.decided_on || '—'}{a.decision && <div className="why">{a.decision}</div>}</td>
                  <td className="num">{a.days_to_decision ?? '—'}</td>
                  <td className="num">{a.open_now ? <Badge tone="good">{a.open_now} open</Badge> : '—'}</td>
                  <td><Ext href={a.url} className="small">posting ↗</Ext></td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      {rows.length > 400 && <p className="muted small">Showing 400 of {fmt(rows.length)} — narrow with search or outcome.</p>}
    </>
  )
}
