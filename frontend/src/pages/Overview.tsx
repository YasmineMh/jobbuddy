import { Link, useNavigate } from 'react-router'
import { useCompanies, useOverview, useSkills } from '../api/queries'
import { BarList, ColumnChart, TableView } from '../components/Charts'
import { CompanyLink, Empty, Ext, Loading, PriorityList, Tile } from '../components/Bits'
import { ago, fmt, pct } from '../lib/format'

export function Overview() {
  const q = useOverview()
  const companies = useCompanies({ days: 180 })
  const skills = useSkills()
  const navigate = useNavigate()
  if (!q.data) return <Loading error={q.error} />
  const { overview: o, weekly, countries, funnel: f } = q.data
  const lr = o.last_run as { started_at?: string; status?: string } | null | undefined
  const top = (companies.data ?? []).filter((c) => !c.followed).slice(0, 8)

  return (
    <>
      <h1>Your job market</h1>
      <p className="sub">
        Tracking since {o.first_data || '—'} · {lr ? `last run ${ago(lr.started_at)} (${lr.status})` : 'no run yet — start one from Runs'}
        {o.current_employer ? ` · ${o.current_employer} is hidden as your current employer` : ''}
      </p>
      <div className="tiles">
        <Tile k="New matches · 7 days" v={fmt(o.matches_7d)} d="first seen this week" />
        <Tile k="Matches this month" v={fmt(o.matches_month)} d="posted since the 1st" />
        <Tile k="Open matches" v={fmt(o.open_matches)} d="seen in the last 45 days, not closed" />
        <Tile k="Companies hiring for you" v={fmt(o.hiring_companies)} d="with a match in 90 days" />
        <Tile k="Following" v={fmt(o.followed)} d={`${fmt(o.saved)} saved roles`} />
        <Tile k="Description coverage" v={pct(o.description_coverage)} d="of matches have full text" />
        <Tile k="Hidden by values tags" v={fmt(o.flagged_open)} d="open roles that pass every other rule — un-hide in Jobs" />
      </div>
      <div className="grid">
        <div className="card span-8">
          <div className="card-head"><h2>Matching roles per week</h2><span className="muted small">by first-seen date</span></div>
          <ColumnChart data={weekly.map((w) => ({
            label: w.week.slice(5), value: w.matches,
            tip: <><b>Week of {w.week}</b><br />{w.matches} matches<br />{w.triaged} postings triaged</>,
          }))} />
          <TableView cols={['Week', 'Matches', 'Triaged']} rows={weekly.map((w) => [w.week, w.matches, w.triaged])} />
        </div>
        <div className="card span-4">
          <h2>Where the matches are · 90 days</h2>
          {countries.length ? (
            <BarList labelW={120} data={countries.slice(0, 10).map((c) => ({
              label: c.name, value: c.n, tip: <><b>{c.name}</b><br />{c.n} matches in 90 days</>,
              onClick: () => navigate(`/jobs?country=${encodeURIComponent(c.code)}&state=all`),
            }))} />
          ) : <Empty>No data yet</Empty>}
          <TableView cols={['Market', 'Matches']} rows={countries.map((c) => [c.name, c.n])} />
        </div>
        <div className="card span-6">
          <div className="card-head"><h2>Companies worth following</h2><Link to="/companies" className="link">All companies →</Link></div>
          {!companies.data ? <Loading error={companies.error} /> : (
            <ul className="list">
              {top.map((c) => (
                <li key={c.id}>
                  <span className="score">{Math.round(c.follow_score ?? 0)}</span>
                  <div className="grow"><CompanyLink id={c.id}>{c.name}</CompanyLink><div className="why">{(c.why ?? []).slice(0, 4).join(' · ')}</div></div>
                  <Ext href={c.linkedin_url} className="small">LinkedIn</Ext>
                </li>
              ))}
            </ul>
          )}
        </div>
        <div className="card span-6">
          <div className="card-head"><h2>Skills to keep learning</h2><Link to="/skills" className="link">Skill insights →</Link></div>
          {!skills.data ? <Loading error={skills.error} /> : (
            <>
              <PriorityList items={skills.data.priorities.slice(0, 8)} />
              <p className="muted small">Based on {fmt(skills.data.stats.sample)} matching postings with full descriptions (last 180 days).</p>
            </>
          )}
        </div>
        <div className="card span-12">
          <div className="card-head">
            <h2>Why postings are filtered out · 90 days</h2>
            <span className="muted small">{fmt(f.total)} triaged → {fmt(f.matches)} matches ({pct(f.matches / Math.max(1, f.total))})</span>
          </div>
          {f.reasons.length ? (
            <BarList labelW={230} data={f.reasons.slice(0, 10).map((r) => ({
              label: r.label, value: r.n,
              tip: <><b>{r.label}</b><br />{fmt(r.n)} postings ({pct(r.n / Math.max(1, f.total))} of everything triaged)</>,
            }))} />
          ) : <Empty>No data in this window</Empty>}
          <TableView cols={['Reason', 'Postings']} rows={f.reasons.map((r) => [r.label, r.n])} />
        </div>
      </div>
    </>
  )
}
