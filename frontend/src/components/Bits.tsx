/** Small shared pieces. */
import type { ReactNode } from 'react'
import { useUpdateCompany, type SkillStat } from '../api/queries'
import { pct, safeUrl } from '../lib/format'
import { useDrawer } from '../lib/drawer'

/** External link to a stored URL, opened in a new tab. Renders nothing for a non-http(s) value. */
export function Ext({ href, children, className }: { href?: string | null; children: ReactNode; className?: string }) {
  const u = safeUrl(href)
  return u ? <a href={u} target="_blank" rel="noopener noreferrer" className={className}>{children}</a> : null
}

export const Tile = ({ k, v, d }: { k: string; v: ReactNode; d: ReactNode }) => (
  <div className="tile"><div className="k">{k}</div><div className="v">{v}</div><div className="d">{d}</div></div>
)

export const Empty = ({ children }: { children: ReactNode }) => <div className="empty">{children}</div>

export function Loading({ error }: { error?: unknown }) {
  if (error) return <div className="empty err">Could not load: {error instanceof Error ? error.message : String(error)}</div>
  return <div className="loading">Loading…</div>
}

/** A link-looking button that opens a company in the side panel. */
export function CompanyLink({ id, children }: { id: number | null | undefined; children: ReactNode }) {
  const drawer = useDrawer()
  if (!id) return <>{children}</>
  return (
    <button type="button" className="linklike" onClick={(e) => { e.stopPropagation(); drawer.openCompany(id) }}>
      {children}
    </button>
  )
}

export function JobLink({ id, children }: { id: number; children: ReactNode }) {
  const drawer = useDrawer()
  return (
    <button type="button" className="linklike" onClick={(e) => { e.stopPropagation(); drawer.openJob(id) }}>
      {children}
    </button>
  )
}

export function FollowButton({ id, followed }: { id: number; followed: number | boolean | null | undefined }) {
  const update = useUpdateCompany()
  const on = !!followed
  return (
    <button type="button" className={'ghost star' + (on ? ' on' : '')} title={on ? 'Unfollow' : 'Follow'}
      aria-label={on ? 'Unfollow' : 'Follow'} aria-pressed={on}
      onClick={(e) => { e.stopPropagation(); update.mutate({ id, followed: !on }) }}>
      {on ? '★' : '☆'}
    </button>
  )
}

type LinkCo = { name: string; linkedin_url?: string | null; careers_url?: string | null; ats?: string | null }

export function CompanyLinks({ c }: { c: LinkCo }) {
  return (
    <>
      {safeUrl(c.linkedin_url) ? <Ext href={c.linkedin_url}>LinkedIn ↗</Ext> : (
        <a href={'https://www.linkedin.com/search/results/companies/?keywords=' + encodeURIComponent(c.name)}
          target="_blank" rel="noopener noreferrer" className="muted"
          title="No verified LinkedIn page stored yet — this is a search">Find on LinkedIn ↗</a>
      )}
      {' · '}
      {safeUrl(c.careers_url) ? <Ext href={c.careers_url}>Careers ↗</Ext> : (
        <span className="muted" title={c.ats === 'none' ? 'No Ashby/Greenhouse/Lever board found' : 'Not looked up yet'}>careers —</span>
      )}
    </>
  )
}

export function PriorityList({ items }: { items: SkillStat[] }) {
  if (!items.length) return <Empty>Not enough descriptions yet — run an enrichment from Runs.</Empty>
  return (
    <ul className="list">
      {items.map((g) => (
        <li key={g.skill}>
          <div className="grow">
            <b>{g.label}</b> <span className="muted small">{g.category}</span>
            <div className="why">
              in {pct(g.share)} of matching roles · required in {pct(g.required_share)} of those
              {g.trend !== null && g.trend !== undefined && Math.abs(g.trend) >= 0.03
                ? ` · ${g.trend > 0 ? '↑' : '↓'} ${pct(Math.abs(g.trend))} vs earlier months` : ''}
            </div>
          </div>
          <span className="meter" title={pct(g.share)}>
            <i style={{ width: `${Math.min(100, Math.round((g.share * 100) / 0.5))}%`, background: 'var(--series-2)' }} />
          </span>
        </li>
      ))}
    </ul>
  )
}

/** <select> bound to a value, with [value, label] options. */
export function Select({ value, onChange, options, label }: {
  value: string; onChange: (v: string) => void; options: [string, string][]; label: string
}) {
  return (
    <select aria-label={label} value={value} onChange={(e) => onChange(e.target.value)}>
      {options.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
    </select>
  )
}

export const Kv = ({ k, children }: { k: string; children: ReactNode }) => (<><dt>{k}</dt><dd>{children}</dd></>)
