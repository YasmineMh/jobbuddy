import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import { fetchDigest, useRuns, useStartJob } from '../api/queries'
import { Badge } from '../components/Badges'
import { Empty, Loading } from '../components/Bits'
import { Markdown } from '../components/Markdown'
import { fmt } from '../lib/format'

const COLS: [label: string, cls?: string, title?: string][] = [
  ['Started'], ['Status'], ['Window'],
  ['Pooled', 'num', 'Everything the job sites returned, including postings seen before and duplicates'],
  ['New', 'num', 'Postings not seen in an earlier run, without duplicates'],
  ['Matches', 'num', 'Passed all your rules'],
  ['Values-tagged', 'num', 'Passed every other rule, but carry one of your values tags'],
  ['Filtered', 'num', 'Ruled out by your profile'],
]

export function Runs() {
  const q = useRuns()
  const start = useStartJob()
  const qc = useQueryClient()
  const [days, setDays] = useState('')
  const [digestId, setDigestId] = useState<number | null>(null)
  const digest = useQuery({ queryKey: ['digest', digestId], queryFn: () => fetchDigest(digestId!), enabled: digestId !== null })

  // When a background job finishes, refresh everything it may have changed.
  const job = q.data?.job
  const wasRunning = useRef(false)
  useEffect(() => {
    if (job?.running) wasRunning.current = true
    else if (wasRunning.current) {
      wasRunning.current = false
      qc.invalidateQueries()
    }
  }, [job?.running, qc])

  if (!q.data) return <Loading error={q.error} />
  const go = (body: Parameters<typeof start.mutate>[0]) => start.mutate(body)

  return (
    <>
      <h1>Runs</h1>
      <p className="sub">Run on demand, or schedule it. A run's window defaults to the days since the last run, so weekly and monthly cadences don't miss anything.</p>
      <div className="card">
        <div className="filters">
          <button type="button" className="primary" disabled={!!job?.running}
            onClick={() => go({ kind: 'run', days: days ? Number(days) : null })}>Run now</button>
          <label>window (days)
            <input type="number" min={1} max={60} placeholder="auto" style={{ width: 80 }} value={days} onChange={(e) => setDays(e.target.value)} />
          </label>
          <button type="button" disabled={!!job?.running} onClick={() => go({ kind: 'enrich', limit: 80 })}>Enrich 80 (descriptions, careers pages, LinkedIn links)</button>
          <button type="button" disabled={!!job?.running} onClick={() => go({ kind: 'recheck', limit: 60 })}>Re-check 60 open matches</button>
          <button type="button" disabled={!!job?.running} onClick={() => go({ kind: 'judge', limit: 20 })}>AI-judge 20 new matches</button>
          <button type="button" disabled={!!job?.running} title="Judge the stored postings again after a profile change" onClick={() => go({ kind: 'refilter' })}>Re-apply my profile</button>
        </div>
        {start.isError && <p><Badge tone="bad">{start.error.message}</Badge></p>}
        {job && (
          <div aria-live="polite">
            <p><Badge tone={job.running ? 'info' : job.exit === 0 ? 'good' : 'bad'}>{job.running ? `${job.kind} running…` : `${job.kind} finished (exit ${job.exit})`}</Badge></p>
            <pre className="log">{job.tail}</pre>
          </div>
        )}
        <p className="muted small">Schedule from a terminal: <code>jobbuddy schedule weekly</code> prints a crontab line (daily / weekly / monthly). A full run can take up to an hour: LinkedIn is read politely, one page at a time.</p>
      </div>
      <h3>History</h3>
      {q.data.runs.length ? (
        <div className="table-wrap">
          <table className="data">
            <thead><tr>{COLS.map(([label, cls, title]) => <th key={label} className={cls} title={title}>{label}</th>)}<th /></tr></thead>
            <tbody>
              {q.data.runs.map((r) => {
                let a: { days?: number } = {}
                try { a = JSON.parse(r.args || '{}') } catch { a = {} }
                return (
                  <tr key={r.id} className={'row' + (digestId === r.id ? ' sel' : '')} tabIndex={0} onClick={() => setDigestId(r.id)}
                    onKeyDown={(e) => e.key === 'Enter' && setDigestId(r.id)}>
                    <td>{r.started_at}</td>
                    <td><Badge tone={r.status === 'ok' ? 'good' : r.status === 'running' ? 'info' : 'bad'}>{r.status}</Badge></td>
                    <td>{a.days ? `${a.days} d` : '—'}</td>
                    <td className="num">{fmt(r.pooled)}</td><td className="num">{fmt(r.new)}</td>
                    <td className="num">{fmt(r.matches)}</td><td className="num">{fmt(r.flagged)}</td><td className="num">{fmt(r.filtered)}</td>
                    <td>Digest →</td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      ) : <div className="card"><Empty>No runs yet. Press “Run now” to start the first one, or look at the <Link to="/settings/sources">searches it will use</Link> first.</Empty></div>}
      <div className="card" style={{ marginTop: 16 }}>
        {digestId === null ? <p className="muted">Pick a run to read its digest.</p>
          : !digest.data ? <Loading error={digest.error} />
          : digest.data.markdown ? <Markdown src={digest.data.markdown} />
          : <p className="muted">No digest for this run.</p>}
      </div>
    </>
  )
}
