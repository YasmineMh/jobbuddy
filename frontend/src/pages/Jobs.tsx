/**
 * Every triaged posting. Filters live in the URL (bookmarkable, back button works); the hidden
 * tags and the sort order are also remembered in localStorage as your defaults.
 */
import { useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router'
import { useJobs, useUpdateJob, type JobRow, type JobsQuery } from '../api/queries'
import { AccessBadge, AiBadge, EmployerBadge, JobBadges, Meter } from '../components/Badges'
import { CompanyLink, Empty, Ext, Loading, Select } from '../components/Bits'
import { useDebounced } from '../lib/hooks'
import { useDrawer } from '../lib/drawer'
import { ago, fmt } from '../lib/format'
import { ACCESS_IDS, HISTORY_TAGS, SHAPE, employerOf, workSetup } from '../lib/labels'
import { pairs, useCountries, useMeta } from '../lib/meta'

const PER_PAGE = 50
export const HIDE_KEY = 'jobbuddy-hide'
const SORT_KEY = 'jobbuddy-sort'

/** URL value -> what the API expects. "all"/"any" are explicit "no filter" choices. */
const DEFAULTS: Record<string, string> = { since: '30', state: 'inbox', verdict: 'match', open: '1' }
const ANY = new Set(['all', 'any'])

function useJobFilters() {
  const [params, setParams] = useSearchParams()
  const get = (k: string) => params.get(k) ?? DEFAULTS[k] ?? ''
  // undefined = the server's defaults: values tags, moves without sponsorship, re-posts
  const hide = params.get('hide') ?? localStorage.getItem(HIDE_KEY) ?? undefined
  const sort = params.get('sort') ?? localStorage.getItem(SORT_KEY) ?? 'score:desc'
  const page = Math.max(1, Number(params.get('page')) || 1)

  const set = (patch: Record<string, string | null>) =>
    setParams((p) => {
      const n = new URLSearchParams(p)
      for (const [k, v] of Object.entries(patch)) {
        if (v === null || v === (DEFAULTS[k] ?? '')) n.delete(k)
        else n.set(k, v)
      }
      if (!('page' in patch)) n.delete('page')
      return n
    })

  const api = (k: string) => (ANY.has(get(k)) ? '' : get(k))
  const query: JobsQuery = {
    q: params.get('q') ?? '', since: api('since'), state: api('state'), verdict: api('verdict'),
    country: get('country'), employer: get('employer'), mode: get('mode'), ai: get('ai'), shape: get('shape'),
    open: get('open'), hide, sort, page,
  }
  return {
    get, query, sort, page, set,
    setHide: (h: string) => { localStorage.setItem(HIDE_KEY, h); set({ hide: h }) },
    setSort: (s: string) => { localStorage.setItem(SORT_KEY, s); set({ sort: s }) },
  }
}

export function Jobs() {
  const f = useJobFilters()
  const country = useCountries()
  const [search, setSearch] = useState(f.query.q ?? '')
  const debounced = useDebounced(search)
  useEffect(() => {
    if (debounced !== (f.query.q ?? '')) f.set({ q: debounced || null })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [debounced])
  const jobs = useJobs(f.query)
  const d = jobs.data
  const pages = Math.max(1, Math.ceil((d?.total ?? 0) / PER_PAGE))
  const exportQs = new URLSearchParams(Object.entries(f.query).filter(([, v]) => v !== undefined).map(([k, v]) => [k, String(v)])).toString()
  const sel = (key: string, label: string, opts: [string, string][]) => (
    <Select label={label} value={f.get(key)} onChange={(v) => f.set({ [key]: v })} options={opts} />
  )

  return (
    <>
      <h1>Jobs</h1>
      <p className="sub">Every posting Job Buddy has triaged. Click a column title to sort; click a row for details. Links are the stored URLs, exactly as the portal returned them.</p>
      <div className="filters">
        <input type="search" placeholder="Search title, company, full text…" aria-label="Search" value={search} onChange={(e) => setSearch(e.target.value)} />
        {sel('since', 'Posted', [['0', 'Posted today'], ['1', 'Since yesterday'], ['3', 'Last 3 days'], ['7', 'Last 7 days'], ['14', 'Last 14 days'], ['30', 'Last 30 days'], ['90', 'Last 90 days'], ['any', 'Any time']])}
        {sel('state', 'State', [['inbox', 'Inbox (untriaged)'], ['all', 'All states'], ['saved', 'Saved'], ['interviewing', 'Interviewing'], ['applied', 'Applied'], ['dismissed', 'Dismissed']])}
        {sel('country', 'Market', [['', 'All markets'], ...Object.entries(country)])}
        {sel('employer', 'Employer', [['', 'All employers'], ['direct', 'Direct employers'], ['consultancy', 'IT services / consulting'], ['recruiter', 'Recruiters'], ['unknown', 'Employer unknown']])}
        {sel('mode', 'Work mode', [['', 'Remote, hybrid, on-site'], ['remote', 'Remote'], ['hybrid', 'Hybrid'], ['onsite', 'On-site']])}
        {sel('ai', 'AI verdict', [['', 'Any AI verdict'], ['worth', 'AI: apply or maybe'], ['apply', 'AI: apply'], ['maybe', 'AI: maybe'], ['skip', 'AI: skip'], ['unjudged', 'Not judged yet']])}
        {sel('verdict', 'Verdict', [['match', 'Matches'], ['flagged', 'Values-tagged only'], ['filtered', 'Filtered out'], ['all', 'Everything']])}
        {sel('shape', 'Role shape', [['', 'All role shapes'], ...Object.entries(SHAPE)])}
        <label className="chk">
          <input type="checkbox" checked={f.get('open') === '1'} onChange={(e) => f.set({ open: e.target.checked ? '1' : '0' })} />Open only
        </label>
        <span className="count">
          {d ? <>{fmt(d.total)} postings · <a href={`/api/export/jobs.csv?${exportQs}`}>Export CSV</a></> : ' '}
        </span>
      </div>
      {d && <Toggles hide={d.hide} counts={d.tag_counts} onChange={f.setHide} />}
      {!d ? <Loading error={jobs.error} /> : d.rows.length ? (
        <div className="table-wrap">
          <JobTable rows={d.rows} showReason={['filtered', 'all'].includes(f.get('verdict'))} sort={d.sort} onSort={f.setSort} country={country} />
        </div>
      ) : (
        <Empty>
          Nothing here with these filters.{' '}
          {f.get('since') !== 'any' && <button type="button" onClick={() => f.set({ since: 'any' })}>Show all time</button>}
        </Empty>
      )}
      <div className="pager">
        <button type="button" disabled={f.page <= 1} onClick={() => f.set({ page: String(f.page - 1) })}>← Prev</button>
        <span className="muted">Page {f.page} of {pages}</span>
        <button type="button" disabled={f.page >= pages} onClick={() => f.set({ page: String(f.page + 1) })}>Next →</button>
      </div>
    </>
  )
}

function Toggles({ hide, counts, onChange }: { hide: string[]; counts?: Record<string, number>; onChange: (h: string) => void }) {
  const hidden = useMemo(() => new Set(hide), [hide])
  const meta = useMeta()
  const [open] = useState(() => matchMedia('(min-width: 761px)').matches)
  const flip = (tag: string) => {
    const n = new Set(hidden)
    if (n.has(tag)) n.delete(tag)
    else n.add(tag)
    onChange([...n].join(','))
  }
  const row = (label: string, tags: [string, string][]) => (
    <div className="toggle-row">
      <span className="lbl">{label}</span>
      {tags.map(([tag, l]) => (
        <button key={tag} type="button" className={'toggle' + (hidden.has(tag) ? ' off' : '')} aria-pressed={!hidden.has(tag)}
          title={hidden.has(tag) ? 'Hidden — click to show' : 'Shown — click to hide'} onClick={() => flip(tag)}>
          {l}<span className="n">{fmt(counts?.[tag] ?? 0)}</span>
        </button>
      ))}
    </div>
  )
  return (
    <details className="toggles-box" open={open}>
      <summary>Show / hide groups · {hidden.size} hidden</summary>
      <div className="toggles">
        {row('Where it can be done:', ACCESS_IDS.map((id) => [id, meta.access_labels[id] ?? id]))}
        {meta.values_tags.length > 0 && row('Values:', pairs(meta.values_tags))}
        {row('Companies where you…', HISTORY_TAGS)}
        {row('Same job, other poster:', [['reposts', 'Re-posts by agencies']])}
      </div>
    </details>
  )
}

const COLS: [string, string, string][] = [
  ['score', 'Score', 'num'], ['ai', 'AI', 'hide-sm'], ['title', 'Role · company', ''], ['employer', 'Employer', 'hide-md'],
  ['access', 'Work setup', ''], ['location', 'Location', 'hide-sm'], ['posted', 'Posted', ''],
  ['applicants', 'Applicants', 'hide-md'], ['skill', 'Skill match', 'hide-md'],
]
const ASC_FIRST = new Set(['title', 'company', 'location', 'employer', 'access', 'applicants'])

function JobTable({ rows, showReason, sort, onSort, country }: {
  rows: JobRow[]; showReason: boolean; sort: string; onSort: (s: string) => void; country: Record<string, string>
}) {
  const [scol, sdir] = sort.split(':')
  return (
    <table className="data jobs">
      <thead>
        <tr>
          {COLS.map(([key, label, cls]) => {
            const active = key === scol
            const next = active ? (sdir === 'desc' ? 'asc' : 'desc') : ASC_FIRST.has(key) ? 'asc' : 'desc'
            return (
              <th key={key} className={cls} aria-sort={active ? (sdir === 'asc' ? 'ascending' : 'descending') : 'none'}>
                <button type="button" className={'sort' + (active ? ' active' : '')} title={`Sort by ${label.toLowerCase()}`} onClick={() => onSort(`${key}:${next}`)}>
                  {label}<span className="arrow" aria-hidden="true">{active ? (sdir === 'asc' ? ' ▲' : ' ▼') : ' ↕'}</span>
                </button>
              </th>
            )
          })}
          {showReason && <th>Filtered because</th>}
          <th className="actions-h" />
        </tr>
      </thead>
      <tbody>{rows.map((r) => <JobRowView key={r.id} r={r} showReason={showReason} country={country} />)}</tbody>
    </table>
  )
}

function JobRowView({ r, showReason, country }: { r: JobRow; showReason: boolean; country: Record<string, string> }) {
  const drawer = useDrawer()
  const meta = useMeta()
  const update = useUpdateJob()
  const toggle = (state: 'saved' | 'dismissed') => update.mutate({ id: r.id, user_state: r.user_state === state ? '' : state })
  const open = () => drawer.openJob(r.id)
  const cls = ['row', r.user_state === 'dismissed' ? 'dim' : '', drawer.job === r.id ? 'sel' : ''].filter(Boolean).join(' ')
  return (
    <tr className={cls} tabIndex={0} onClick={(e) => !(e.target as HTMLElement).closest('a,button') && open()}
      onKeyDown={(e) => e.key === 'Enter' && e.target === e.currentTarget && open()}>
      <td className="num score-cell">{r.score === null || r.score === undefined ? '—' : Math.round(r.score)}</td>
      <td className="hide-sm"><AiBadge verdict={r.ai_verdict} score={r.ai_score} summary={r.ai_summary} short /></td>
      <td className="main-cell">
        <div className="role">{r.title}</div>
        <div className="co"><CompanyLink id={r.company_id}>{r.company}</CompanyLink><span className="only-md"> · {employerOf(r.employer_type)[1]}</span></div>
        <div><JobBadges r={r} /></div>
      </td>
      <td className="hide-md"><EmployerBadge type={r.employer_type} industry={r.industry} /></td>
      <td><AccessBadge access={r.access} /><div className="small muted">{workSetup(r, country)}</div></td>
      <td className="hide-sm small">{r.location || country[r.country ?? ''] || '—'}</td>
      <td className="nowrap" title={r.posted_date || r.first_seen || ''}>{ago(r.posted_date || r.first_seen)}</td>
      <td className="hide-md small">{r.applicants || '—'}</td>
      <td className="hide-md"><Meter x={r.skill_match} /></td>
      {showReason && <td className="small">{meta.bucket_labels[r.filter_bucket ?? ''] ?? r.filter_bucket ?? '—'}</td>}
      <td className="actions">
        <Ext href={r.url} className="small">Open ↗</Ext>{' '}
        <button type="button" className={'ghost star' + (r.user_state === 'saved' ? ' on' : '')} title="Save" aria-label="Save" aria-pressed={r.user_state === 'saved'} onClick={() => toggle('saved')}>☆</button>
        <button type="button" className="ghost" title="Dismiss" aria-label="Dismiss" aria-pressed={r.user_state === 'dismissed'} onClick={() => toggle('dismissed')}>✕</button>
      </td>
    </tr>
  )
}
