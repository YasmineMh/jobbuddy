import { useState } from 'react'
import { useCompanies } from '../api/queries'
import { useCountries } from '../lib/meta'
import { Badge, HistoryBadge } from '../components/Badges'
import { CompanyLinks, Empty, FollowButton, Loading, Select } from '../components/Bits'
import { useDebounced } from '../lib/hooks'
import { useDrawer } from '../lib/drawer'
import { ago, fmt } from '../lib/format'

export function Companies() {
  const [search, setSearch] = useState('')
  const [followed, setFollowed] = useState('')
  const [history, setHistory] = useState('')
  const [days, setDays] = useState('180')
  const q = useDebounced(search)
  const res = useCompanies({ q, followed, history, days: Number(days) })
  const country = useCountries()
  const drawer = useDrawer()
  const rows = res.data ?? []

  return (
    <>
      <h1>Companies</h1>
      <p className="sub">Ranked by how consistently they post roles that fit you. Following a company adds its careers board to every run.</p>
      <div className="filters">
        <input type="search" placeholder="Search companies…" aria-label="Search companies" value={search} onChange={(e) => setSearch(e.target.value)} />
        <Select label="Followed" value={followed} onChange={setFollowed} options={[['', 'All companies'], ['1', '★ Followed only']]} />
        <Select label="History" value={history} onChange={setHistory} options={[['', 'Any history'], ['never', 'Never applied'], ['rejected', 'Rejected me'], ['interviewed', 'Interviewed, not hired'], ['applied', 'Applied, no answer'], ['offer', 'Offer']]} />
        <Select label="Window" value={days} onChange={setDays} options={[['90', 'Last 90 days'], ['180', 'Last 180 days'], ['365', 'Last year']]} />
        <span className="count">{fmt(rows.length)} companies</span>
      </div>
      {!res.data ? <Loading error={res.error} /> : !rows.length ? <Empty>No companies match.</Empty> : (
        <div className="table-wrap">
          <table className="data">
            <thead>
              <tr><th /><th className="num">Follow score</th><th>Company</th><th className="num">Matches</th><th className="num">Open</th><th>Last posted</th><th>Markets</th><th>Links</th></tr>
            </thead>
            <tbody>
              {rows.map((c) => {
                const open = () => drawer.openCompany(c.id)
                return (
                  <tr key={c.id} className={'row' + (drawer.company === c.id ? ' sel' : '')} tabIndex={0}
                    onClick={(e) => !(e.target as HTMLElement).closest('a,button') && open()}
                    onKeyDown={(e) => e.key === 'Enter' && e.target === e.currentTarget && open()}>
                    <td><FollowButton id={c.id} followed={c.followed} /></td>
                    <td className="num">{Math.round(c.follow_score ?? 0)}</td>
                    <td>
                      <div className="role">{c.name}</div>
                      <div className="why">{(c.why ?? []).join(' · ')}</div>
                      {c.history ? <HistoryBadge r={c} /> : c.applied_before ? <Badge tone="warn">applied before</Badge> : null}
                      {c.employer_type && c.employer_type !== 'direct' && <Badge>{c.employer_type}</Badge>}
                      {c.industry && <Badge>{c.industry}</Badge>}
                    </td>
                    <td className="num">{c.n}</td>
                    <td className="num">{c.open_now || 0}</td>
                    <td>{ago(c.last_posted)}</td>
                    <td className="small">{(c.countries ?? '').split(',').filter(Boolean).map((x) => country[x] ?? x).join(', ') || '—'}</td>
                    <td className="small"><CompanyLinks c={c} /></td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}
