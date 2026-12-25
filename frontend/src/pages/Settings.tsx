/**
 * Settings, stored in the local database. The source forms are generated from the server's schema
 * (src/jobbuddy/sources), so a new source added there appears here with no front-end change.
 */
import { useEffect, useState } from 'react'
import { NavLink, useParams } from 'react-router'
import type { Schemas } from '../api/client'
import { useResetSettings, useSaveSettings, useSettings } from '../api/queries'
import { Badge } from '../components/Badges'
import { Loading } from '../components/Bits'
import { ProfileForm } from './Profile'

type SettingsPage = Schemas['SettingsPage']
type SourceSchema = Schemas['SourceSchema']
type ProviderInfo = Schemas['Provider']
type Values = Record<string, unknown>

const SECTIONS: [string, string][] = [['profile', 'Your profile'], ['sources', 'Job sources'], ['ai', 'AI judge'], ['data', 'Your data']]

function useFlash() {
  const [msg, setMsg] = useState<{ text: string; bad?: boolean } | null>(null)
  useEffect(() => {
    if (!msg) return
    const t = setTimeout(() => setMsg(null), 4000)
    return () => clearTimeout(t)
  }, [msg])
  return [msg, setMsg] as const
}

export function Settings() {
  const { section = 'sources' } = useParams()
  const q = useSettings()
  const [msg, flash] = useFlash()
  return (
    <>
      <h1>Settings</h1>
      <p className="sub">Stored in your local database and used from the next run. Nothing is sent anywhere, except to the AI judge if you turn it on.</p>
      <div className="subtabs">
        {SECTIONS.map(([k, l]) => <NavLink key={k} to={`/settings/${k}`} className={section === k ? 'active' : ''}>{l}</NavLink>)}
      </div>
      <div className="save-msg" role="status">{msg && <Badge tone={msg.bad ? 'bad' : 'good'}>{msg.text}</Badge>}</div>
      {section === 'profile' ? <ProfileForm flash={flash} />
        : !q.data ? <Loading error={q.error} />
        : section === 'ai' ? <AiForm key={JSON.stringify(q.data.values.ai)} d={q.data} flash={flash} />
        : section === 'data' ? <DataHelp />
        : q.data.sources_schema.map((src) => (
          <SourceCard key={src.id + JSON.stringify(q.data.values.sources[src.id])} src={src} value={q.data.values.sources[src.id] ?? {}} flash={flash} />
        ))}
    </>
  )
}

export type Flash = (m: { text: string; bad?: boolean }) => void

function AiForm({ d, flash }: { d: SettingsPage; flash: Flash }) {
  const save = useSaveSettings()
  const reset = useResetSettings()
  const [v, setV] = useState(d.values.ai)
  const set = <K extends keyof typeof v>(k: K, val: (typeof v)[K]) => setV({ ...v, [k]: val })
  const p = d.providers.find((x) => x.id === v.provider)
  const submit = () => save.mutate({ section: 'ai', value: v }, {
    onSuccess: () => flash({ text: 'Saved' }), onError: (e) => flash({ text: e.message, bad: true }),
  })
  return (
    <div className="card form">
      <p>An AI reads each new match in full against your profile and the criteria below, and says apply / maybe / skip with reasons, like pasting the ad into a chat yourself. The rules still run first, so it only reads what passes them. It runs the CLI you already use and are signed in to (Claude Code or Codex), so it counts against that plan; no API key is needed.</p>
      <label><span>Back end</span>
        <select value={v.provider} onChange={(e) => {
          const next = d.providers.find((x) => x.id === e.target.value)
          setV({ ...v, provider: e.target.value, model: next?.default_model ?? '' })
        }}>
          {d.providers.map((x) => <option key={x.id} value={x.id}>{x.label}</option>)}
        </select>
      </label>
      {p && p.id !== 'off' && (
        <p className="small"><Badge tone={p.available ? 'good' : 'bad'}>{p.available ? 'ready' : 'not available'}</Badge> {p.message}</p>
      )}
      {p && p.id !== 'off' && <ModelField provider={p} value={v.model} onChange={(m) => set('model', m)} />}
      <label><span>Judge per run</span>
        <input type="number" min={0} max={200} style={{ width: 90 }} value={v.auto_per_run} onChange={(e) => set('auto_per_run', Number(e.target.value))} />
        <span className="muted small">newest matches first, at the end of each run (0 = only when you click)</span>
      </label>
      <div className="field-col">
        <span>Your criteria, in your own words (empty = the default shown greyed out)</span>
        <textarea rows={18} placeholder={d.default_criteria} value={v.criteria} onChange={(e) => set('criteria', e.target.value)} />
        <button type="button" className="ghost small" onClick={() => set('criteria', d.default_criteria)}>Start from the default text</button>
      </div>
      <div className="field-col">
        <span>Evaluation guide (optional): a longer scoring method to send along</span>
        <textarea rows={5} value={v.guide} onChange={(e) => set('guide', e.target.value)} />
      </div>
      <div className="actions-row">
        <button type="button" className="primary" disabled={save.isPending} onClick={submit}>Save</button>
        <button type="button" className="ghost" onClick={() => confirm('Reset to the defaults?') && reset.mutate({ section: 'ai' })}>Reset</button>
      </div>
    </div>
  )
}

const modelLabel = (m: string) => (m === '' ? "the tool's default model" : m)

/** A fixed list (Claude Code) or a suggestion list plus free text (Codex: any model your account has). */
function ModelField({ provider, value, onChange }: { provider: ProviderInfo; value: string; onChange: (m: string) => void }) {
  if (!provider.free_model) {
    return (
      <label><span>Model</span>
        <select value={value} onChange={(e) => onChange(e.target.value)}>
          {provider.models.map((m) => <option key={m} value={m}>{modelLabel(m)}</option>)}
        </select>
        <span className="muted small">the first is the most thorough; the others use less of your plan</span>
      </label>
    )
  }
  const listId = `models-${provider.id}`
  return (
    <label><span>Model</span>
      <input type="search" list={listId} value={value} placeholder="empty = the tool's default model" style={{ width: 260 }}
        onChange={(e) => onChange(e.target.value.trim())} />
      <datalist id={listId}>{provider.models.filter(Boolean).map((m) => <option key={m} value={m} />)}</datalist>
      <span className="muted small">any model name your account offers; leave empty for the default</span>
    </label>
  )
}

type Row = Record<string, string>
const asLines = (x: unknown) => (Array.isArray(x) ? (x as string[]).join('\n') : '')
const asRows = (x: unknown): Row[] => (Array.isArray(x) ? (x as Row[]).map((r) => ({ ...r })) : [])

function SourceCard({ src, value, flash }: { src: SourceSchema; value: Values; flash: Flash }) {
  const save = useSaveSettings()
  const reset = useResetSettings()
  const [v, setV] = useState<Values>(() => {
    const init: Values = { enabled: !!value.enabled }
    for (const f of src.fields) init[f.key] = f.type === 'lines' ? asLines(value[f.key]) : f.type === 'rows' ? asRows(value[f.key]) : value[f.key]
    return init
  })
  const set = (k: string, x: unknown) => setV((cur) => ({ ...cur, [k]: x }))
  const enabled = !!value.enabled
  const summary = src.fields.filter((f) => Array.isArray(value[f.key])).map((f) => `${(value[f.key] as unknown[]).length} ${f.label.toLowerCase()}`).join(' · ')

  const submit = () => {
    const out: Values = { enabled: v.enabled }
    for (const f of src.fields) {
      const x = v[f.key]
      out[f.key] = f.type === 'lines' ? String(x ?? '').split(/[\n,]+/).map((s) => s.trim()).filter(Boolean) : x
    }
    save.mutate({ section: 'sources', value: { [src.id]: out } }, {
      onSuccess: () => flash({ text: 'Saved' }), onError: (e) => flash({ text: e.message, bad: true }),
    })
  }

  return (
    <details className={'card source' + (enabled ? '' : ' off')}>
      <summary><b>{src.label}</b> <Badge tone={enabled ? 'good' : 'plain'}>{enabled ? 'on' : 'off'}</Badge> <span className="muted small">{summary}</span></summary>
      <p className="muted small">{src.help}</p>
      <label><span>Enabled</span><input type="checkbox" checked={!!v.enabled} onChange={(e) => set('enabled', e.target.checked)} /></label>
      {src.fields.map((f) => {
        if (f.type === 'int') return (
          <label key={f.key}><span>{f.label}</span>
            <input type="number" min={f.min ?? undefined} max={f.max ?? undefined} style={{ width: 90 }} value={String(v[f.key] ?? '')} onChange={(e) => set(f.key, Number(e.target.value))} />
          </label>
        )
        if (f.type === 'bool') return (
          <label key={f.key}><span>{f.label}</span><input type="checkbox" checked={!!v[f.key]} onChange={(e) => set(f.key, e.target.checked)} /></label>
        )
        if (f.type === 'text') return (
          <label key={f.key}><span>{f.label}</span><input type="search" value={String(v[f.key] ?? '')} onChange={(e) => set(f.key, e.target.value)} /></label>
        )
        if (f.type === 'lines') {
          const text = String(v[f.key] ?? '')
          return (
            <div className="field-col" key={f.key}>
              <span>{f.label} ({text.split(/[\n,]+/).filter((s) => s.trim()).length})</span>
              <textarea rows={6} className="mono" value={text} onChange={(e) => set(f.key, e.target.value)} />
            </div>
          )
        }
        const rows = (v[f.key] as Row[]) ?? []
        const setRows = (r: Row[]) => set(f.key, r)
        return (
          <div className="field-col" key={f.key}>
            <span>{f.label} ({rows.length})</span>
            <div className="table-wrap">
              <table className="data edit">
                <thead><tr>{f.columns.map(([, l]) => <th key={l}>{l}</th>)}<th /></tr></thead>
                <tbody>
                  {rows.map((r, i) => (
                    <tr key={i}>
                      {f.columns.map(([k, l]) => (
                        <td key={k}><input type="text" aria-label={l} value={r[k] ?? ''} onChange={(e) => setRows(rows.map((x, j) => (j === i ? { ...x, [k]: e.target.value } : x)))} /></td>
                      ))}
                      <td><button type="button" className="ghost" title="Remove" aria-label="Remove row" onClick={() => setRows(rows.filter((_, j) => j !== i))}>✕</button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <button type="button" className="ghost small" onClick={() => setRows([...rows, Object.fromEntries(f.columns.map(([k]) => [k, '']))])}>+ Add row</button>
          </div>
        )
      })}
      <div className="actions-row">
        <button type="button" className="primary" disabled={save.isPending} onClick={submit}>Save</button>
        <button type="button" className="ghost" onClick={() => confirm('Reset this source to its default searches?') && reset.mutate({ section: 'sources', item: src.id })}>Reset to defaults</button>
      </div>
    </details>
  )
}

function DataHelp() {
  return (
    <div className="card form">
      <p>Your profile, settings, postings and history live in one database on this machine, outside the code (<code>jobbuddy where</code> prints the folder).</p>
      <p>To use your data on another machine:</p>
      <pre className="log">{'jobbuddy export ~/jobbuddy-backup.zip   # here\njobbuddy import ~/jobbuddy-backup.zip   # on the other machine'}</pre>
      <p className="muted small">Keep the zip private: it contains your profile and application history.</p>
    </div>
  )
}
