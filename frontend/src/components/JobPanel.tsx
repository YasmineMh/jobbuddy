import { Link } from 'react-router'
import type { Schemas } from '../api/client'
import { useJob, useJudge, useUpdateJob, type AiAnswer, type JobDetail } from '../api/queries'
import { pct } from '../lib/format'
import { AI, SHAPE, VISA_LABEL, employerOf, workSetup } from '../lib/labels'
import { useCountries, useMeta, useValueLabel } from '../lib/meta'
import { AccessBadge, Badge, EmployerBadge, HistoryBadge, JobBadges } from './Badges'
import { CompanyLink, Ext, JobLink, Kv, Loading } from './Bits'

type UserState = NonNullable<Schemas['JobUpdate']['user_state']>
const STATES: [UserState, string][] = [['', 'Inbox'], ['saved', '☆ Saved'], ['interviewing', 'Interviewing'], ['applied', 'Applied'], ['dismissed', 'Dismissed']]

export function JobPanel({ id }: { id: number }) {
  const q = useJob(id)
  const country = useCountries()
  const meta = useMeta()
  const valueLabel = useValueLabel()
  const update = useUpdateJob()
  if (!q.data) return <Loading error={q.error} />
  const d = q.data
  const req = d.skills.filter((x) => x.required)
  const nice = d.skills.filter((x) => !x.required)
  const obs = d.observations.filter((o) => o.applicants_n !== null)
  const same = d.same_job

  return (
    <div>
      <div className="muted small">{d.company}{d.industry ? ` · ${d.industry}` : ''}</div>
      <h1>{d.title}</h1>
      <div><AccessBadge access={d.access} /><EmployerBadge type={d.employer_type} industry={d.industry} /><JobBadges r={d} /></div>
      <div className="links">
        <Ext href={d.url}>Open posting ↗</Ext>
        {d.careers_url !== d.url && <Ext href={d.careers_url}>Careers page posting ↗</Ext>}
        <Ext href={d.company_careers}>Company careers board ↗</Ext>
        <Ext href={d.linkedin_url}>Company on LinkedIn ↗</Ext>
        <CompanyLink id={d.company_id}>Company profile →</CompanyLink>
      </div>
      <div className="state-buttons" role="group" aria-label="Your status for this posting">
        {STATES.map(([v, l]) => (
          <button key={v} type="button" className={d.user_state === v ? 'on' : ''} aria-pressed={d.user_state === v}
            onClick={() => update.mutate({ id, user_state: v })}>{l}</button>
        ))}
      </div>
      <textarea placeholder="Private note…" defaultValue={d.user_note ?? ''} aria-label="Private note"
        onBlur={(e) => e.target.value !== (d.user_note ?? '') && update.mutate({ id, user_note: e.target.value })} />

      <AiBox d={d} />

      <h3>Can you do it from {meta.home_name}?</h3>
      <dl className="kv">
        <Kv k="Verdict"><AccessBadge access={d.access} />{!d.access && '—'}</Kv>
        <Kv k="Work setup">{workSetup(d, country)}</Kv>
        <Kv k="Visa">{VISA_LABEL[d.visa ?? ''] ?? '—'}</Kv>
        {d.access_note && <Kv k="Because"><span className="quote">{d.access_note}</span></Kv>}
        {d.access === 'home' && (d.visa === 'local_only' || d.visa === 'none') && (
          <Kv k="Note">Asks for existing work rights in {meta.home_name}. If you live there on a permit, whether it lets you change employer depends on its type: check before applying.</Kv>
        )}
      </dl>

      {same.length > 0 && (
        <>
          <h3>Same job also posted by {same.length} other{same.length > 1 ? 's' : ''}</h3>
          <ul className="list">
            {same.map((m) => {
              const [tone, txt] = employerOf(m.employer_type)
              return (
                <li key={m.id}>
                  <div className="grow">
                    <JobLink id={m.id}>{m.company}</JobLink>{' '}
                    <Badge tone={tone}>{txt}</Badge>
                    {!!m.dup_primary && <Badge tone="info">shown copy</Badge>}
                    <div className="why">{m.title} · {m.location ?? ''} · {m.posted_date ?? m.first_seen}</div>
                  </div>
                  <Ext href={m.url} className="small">↗</Ext>
                </li>
              )
            })}
          </ul>
          <p className="muted small">Matched on the text of the ads. Apply through the direct employer's ad when there is one.</p>
        </>
      )}

      <h3>At a glance</h3>
      <dl className="kv">
        <Kv k="Opportunity score">{d.score === null || d.score === undefined ? '—' : Math.round(d.score)}</Kv>
        <Kv k="Skill match">{d.skill_match === null || d.skill_match === undefined ? '—' : `${pct(d.skill_match)} of required skills`}</Kv>
        <Kv k="Location">{d.location || '—'}{d.country ? ` · ${country[d.country] ?? d.country}` : ''}</Kv>
        <Kv k="Posted">{d.posted_date || '—'}</Kv>
        <Kv k="First / last seen">{d.first_seen || '—'} / {d.last_seen || '—'}</Kv>
        <Kv k="Applicants">{d.applicants || '—'}</Kv>
        <Kv k="Employer"><EmployerBadge type={d.employer_type} industry={d.industry} />{d.industry ? ` LinkedIn industry: ${d.industry}` : ''}</Kv>
        <Kv k="Role shape">{SHAPE[d.shape ?? ''] ?? '—'}</Kv>
        <Kv k="On-focus content">{d.ai_tier || '—'}</Kv>
        <Kv k="Link check">{d.link_status ? `${d.link_status} · ${d.checked_at ?? ''}` : 'not yet verified'}</Kv>
        {d.closed_at && <Kv k="Closed">{d.closed_at}</Kv>}
        {d.verdict === 'filtered' && <Kv k="Filtered because">{[meta.bucket_labels[d.filter_bucket ?? ''] ?? d.filter_bucket, d.filter_reason].filter(Boolean).join(' — ')}</Kv>}
        {d.flags && (
          <Kv k="Values tags">
            {d.flags.split(',').map((t) => valueLabel(t)).join(', ')}
            {d.verdict === 'flagged' ? ' — passes every other rule' : ''}
            {d.filter_reason && d.verdict === 'flagged' ? ` · ${d.filter_reason}` : ''}
          </Kv>
        )}
        {!!d.applied_before && (
          <Kv k="Your history here">
            {d.history ? <HistoryBadge r={d} /> : 'applied before'}{' '}
            <CompanyLink id={d.company_id}>see applications →</CompanyLink>
          </Kv>
        )}
        {d.evidence && <Kv k="Evidence">{d.evidence}</Kv>}
        {d.judgement && <Kv k="Written verdict">{d.judgement_tier ?? ''} — {d.judgement}</Kv>}
        {obs.length > 1 && <Kv k="Applicants over time">{obs.map((o) => `${(o.seen_at ?? '').slice(0, 10)}: ${o.applicants_n}`).join(' → ')}</Kv>}
      </dl>

      <h3>Requested skills · {req.length} required, {nice.length} nice-to-have</h3>
      {d.skills.length ? (
        <div>
          {[...req, ...nice].map((x) => (
            <span key={x.skill} className={`chip ${x.have ? 'have' : 'gap'}${x.required ? '' : ' nice'}`}
              title={`${x.category}${x.have ? ' · on your profile' : ' · gap'}${x.required ? '' : ' · nice-to-have'}`}>{x.label}</span>
          ))}
        </div>
      ) : <p className="muted">No description stored yet — skills unknown.</p>}
      <p className="muted small">Filled = on your profile · dashed = a gap · faded = nice-to-have (heuristic).</p>

      <h3>Description</h3>
      {d.description ? (
        <div>
          <p className="muted small">Source: {d.description.source} · fetched {d.description.fetched_at} · {d.description.guard ?? ''}</p>
          <div className="desc">{d.description.text}</div>
        </div>
      ) : (
        <p className="muted">Not fetched yet. Enrichment (Runs page) backfills descriptions; the careers-page copy is preferred when one exists.</p>
      )}
    </div>
  )
}

function parseAnswer(raw: string | null | undefined): AiAnswer | null {
  if (!raw) return null
  try {
    return JSON.parse(raw) as AiAnswer
  } catch {
    return null
  }
}

function AiBox({ d }: { d: JobDetail }) {
  const judge = useJudge()
  const meta = useMeta()
  const prev = parseAnswer(d.ai_json)
  const ask = () => judge.mutate(d.id)
  const list = (title: string, items?: string[]) =>
    items && items.length > 0 ? (<><div className="small muted">{title}</div><ul className="tight">{items.map((x, i) => <li key={i}>{x}</li>)}</ul></>) : null

  let body
  if (judge.isPending) {
    body = <p className="muted">Reading the posting… (usually 20–60 seconds)</p>
  } else if (judge.isError) {
    body = <p><span className="b bad">{judge.error.message}</span> <Link to="/settings/ai">AI settings →</Link></p>
  } else if (prev) {
    const [tone, txt] = AI[prev.verdict] ?? ['plain', prev.verdict]
    body = (
      <>
        <div className="ai-head">
          <Badge tone={tone}>{txt}</Badge><b> {prev.fit_score ?? '—'}/100</b>
          <span className="muted small"> · {d.ai_model ?? ''}{d.judged_at ? ' · ' + d.judged_at.slice(0, 16) : ''}</span>
          <button type="button" className="ghost small" onClick={ask}>↻ Ask again</button>
        </div>
        <p>{prev.one_line ?? ''}</p>
        {list('Dealbreakers', prev.dealbreakers)}
        {list('Strengths', prev.strengths)}
        {list('Gaps', prev.gaps)}
        {prev.from_home && <><div className="small muted">From {meta.home_name}</div><p className="small">{prev.from_home}</p></>}
        {prev.worth_a_move && <><div className="small muted">Worth leaving your current job?</div><p className="small">{prev.worth_a_move}</p></>}
      </>
    )
  } else {
    body = (
      <>
        <div className="ai-head">
          <b>Should you apply?</b>
          <button type="button" className="primary" onClick={ask} disabled={!d.description}
            title={d.description ? '' : 'No description stored yet'}>Ask AI</button>
        </div>
        <p className="muted small">The AI back end chosen in Settings reads the full posting against your profile and your criteria.</p>
      </>
    )
  }
  return (<><h3>AI verdict</h3><div className="ai-box" aria-live="polite">{body}</div></>)
}
