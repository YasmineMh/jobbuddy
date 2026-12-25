import { useState } from 'react'
import { useTargets } from '../api/queries'
import { useCountries, useMeta } from '../lib/meta'
import { Badge, HistoryBadge } from '../components/Badges'
import { CompanyLinks, Empty, FollowButton, Loading, Select } from '../components/Bits'
import { useDrawer } from '../lib/drawer'
import { ago, fmt } from '../lib/format'
import { ACTION } from '../lib/labels'

export function Targets() {
  const q = useTargets()
  const country = useCountries()
  const meta = useMeta()
  const drawer = useDrawer()
  const [action, setAction] = useState('')
  const [search, setSearch] = useState('')
  const s = search.toLowerCase()
  const list = (q.data ?? []).filter((r) => (!action || r.action === action) && (!s || r.name.toLowerCase().includes(s)))

  return (
    <>
      <h1>Best companies to target</h1>
      <p className="sub">
        Direct employers (not IT-services firms or recruiters) that keep hiring for your profile over the last 12 months. Ranked on: how often they hire for it, skill overlap, whether you can do it from {meta.home_name} or they sponsor, your markets, competition, and your history with them.
        {' '}Apply now = a matching role is open · Watch = nothing open, keep an eye on them · Wait = they rejected you too recently (the wait is set in your profile).
      </p>
      <div className="filters">
        <input type="search" placeholder="Search companies…" aria-label="Search companies" value={search} onChange={(e) => setSearch(e.target.value)} />
        <Select label="Action" value={action} onChange={setAction} options={[['', 'All'], ['apply now', 'Apply now'], ['watch', 'Watch'], ['wait', 'Wait (cool-down)']]} />
        <span className="count">{fmt(list.length)} companies</span>
      </div>
      {!q.data ? <Loading error={q.error} /> : !list.length ? <Empty>No companies match.</Empty> : (
        <div className="table-wrap">
          <table className="data">
            <thead>
              <tr>
                <th /><th className="num">Score</th><th>Company · why</th><th className="hide-sm">Next step</th>
                <th className="num hide-sm">Open</th><th className="hide-sm">Last posted</th><th className="hide-md">Markets</th><th className="hide-md">Links</th>
              </tr>
            </thead>
            <tbody>
              {list.map((c) => {
                const [tone, txt] = ACTION[c.action] ?? ['plain', c.action]
                const open = () => drawer.openCompany(c.id)
                return (
                  <tr key={c.id} className={'row' + (drawer.company === c.id ? ' sel' : '')} tabIndex={0}
                    onClick={(e) => !(e.target as HTMLElement).closest('a,button') && open()}
                    onKeyDown={(e) => e.key === 'Enter' && e.target === e.currentTarget && open()}>
                    <td><FollowButton id={c.id} followed={c.followed} /></td>
                    <td className="num">{Math.round(c.score)}</td>
                    <td className="main-cell">
                      <div className="role">{c.name}{c.industry && <span className="muted small"> · {c.industry}</span>}</div>
                      <div className="why">{c.why.join(' · ')}</div>
                      <span className={`b only-sm ${tone}`}>{txt}{c.cooldown ? ` · from ${c.cooldown}` : ''}</span>
                      <HistoryBadge r={c} />
                    </td>
                    <td className="hide-sm"><Badge tone={tone}>{txt}</Badge>{c.cooldown && <div className="small muted">from {c.cooldown}</div>}</td>
                    <td className="num hide-sm">{c.open_now || 0}</td>
                    <td className="hide-sm nowrap">{ago(c.last_posted)}</td>
                    <td className="small hide-md">{(c.countries ?? '').split(',').filter(Boolean).map((x) => country[x] ?? x).join(', ') || '—'}</td>
                    <td className="small hide-md"><CompanyLinks c={c} /></td>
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
