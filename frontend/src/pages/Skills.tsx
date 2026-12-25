import { useState } from 'react'
import { useSkills } from '../api/queries'
import { Badge } from '../components/Badges'
import { BarList, Sparkline, TableView } from '../components/Charts'
import { Empty, Loading, PriorityList, Select } from '../components/Bits'
import { fmt, pct } from '../lib/format'

export function Skills() {
  const q = useSkills()
  const [cat, setCat] = useState('')
  if (!q.data) return <Loading error={q.error} />
  const { stats: st, priorities, months: m, categories } = q.data
  const rows = st.skills.filter((x) => !cat || x.category === cat).slice(0, 28)
  const series = Object.entries(m.series)
  const shared = Math.max(0.05, ...series.flatMap(([, v]) => v))
  const rising = st.skills.filter((x) => x.trend !== null && x.trend !== undefined && x.postings >= 5)
    .sort((a, b) => (b.trend ?? 0) - (a.trend ?? 0)).slice(0, 8)

  return (
    <>
      <h1>Skill insights</h1>
      <p className="sub">What matching roles ask for, from {fmt(st.sample)} postings with full descriptions (last 180 days). Extraction is rule-based and identical every run, so trends compare like with like.</p>
      <div className="grid">
        <div className="card span-5">
          <h2>Learning priorities</h2>
          <p className="muted small">Skills you don't list yet, ranked by how often matching roles require them (plus momentum).</p>
          <PriorityList items={priorities} />
        </div>
        <div className="card span-7">
          <div className="card-head">
            <h2>Demand by skill</h2>
            <Select label="Category" value={cat} onChange={setCat} options={[['', 'All categories'], ...categories.map((c): [string, string] => [c, c])]} />
          </div>
          <div className="legend">
            <span><i style={{ background: 'var(--series-1)' }} />On your profile</span>
            <span><i style={{ background: 'var(--series-2)' }} />Gap</span>
          </div>
          {rows.length ? (
            <BarList valueFmt={pct} labelW={220} data={rows.map((x) => ({
              label: x.label, value: x.share, color: x.have ? 'var(--series-1)' : 'var(--series-2)',
              tip: (
                <><b>{x.label}</b> · {x.have ? 'on your profile' : 'gap'}<br />{x.postings} postings ({pct(x.share)})<br />required in {pct(x.required_share)} of them
                  {x.trend !== null && x.trend !== undefined && <><br />last 60 days {pct(x.recent_share)} vs before {pct(x.prior_share)}</>}</>
              ),
            }))} />
          ) : <Empty>No data</Empty>}
          <TableView cols={['Skill', 'Category', 'Postings', 'Share', 'Required', 'Trend', 'You']}
            rows={rows.map((x) => [x.label, x.category, x.postings, pct(x.share), pct(x.required_share),
              x.trend === null || x.trend === undefined ? '—' : (x.trend > 0 ? '+' : '') + pct(x.trend), x.have ? 'yes' : 'gap'])} />
        </div>
        {m.months.length > 1 && (
          <div className="card span-12">
            <h2>Top skills month by month</h2>
            <p className="muted small">Share of matching postings (with descriptions) mentioning each skill, on one shared scale. Hover for values; sample sizes: {m.months.map((x, i) => `${x} n=${m.base[i]}`).join(', ')}</p>
            <div className="grid">
              {series.map(([sid, vals]) => {
                const info = st.skills.find((x) => x.skill === sid)
                return (
                  <div className="span-4" key={sid}>
                    <div className="small"><b>{info?.label ?? sid}</b> <span className="muted">{pct(vals[vals.length - 1])} latest{info?.have ? ' · on your profile' : ' · gap'}</span></div>
                    <Sparkline values={vals} labels={m.months} color={info?.have ? 'var(--series-1)' : 'var(--series-2)'} max={shared} />
                  </div>
                )
              })}
            </div>
          </div>
        )}
        {rising.length > 0 && (
          <div className="card span-12">
            <h2>Moving fastest (last 60 days vs. earlier)</h2>
            <ul className="list">
              {rising.map((x) => (
                <li key={x.skill}>
                  <span className="score">{(x.trend ?? 0) > 0 ? '+' : ''}{pct(x.trend)}</span>
                  <div className="grow">
                    <b>{x.label}</b> {x.have ? <Badge tone="info">on your profile</Badge> : <Badge tone="warn">gap</Badge>}
                    <div className="why">{pct(x.prior_share)} → {pct(x.recent_share)} of matching roles</div>
                  </div>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </>
  )
}
