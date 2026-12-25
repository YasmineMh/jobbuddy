/**
 * Your profile: the only personal input the rules use. The same form serves the first-run Setup page
 * and Settings → Your profile. Choices come from the server, so a new stack or focus area shows up
 * here by itself.
 */
import { useState, type ReactNode } from 'react'
import { Link, useNavigate } from 'react-router'
import type { Schemas } from '../api/client'
import { useProfile, useSaveProfile, useStartJob } from '../api/queries'
import { Badge } from '../components/Badges'
import { Loading } from '../components/Bits'
import { HIDE_KEY } from './Jobs'
import type { Flash } from './Settings'

type Profile = Schemas['ProfileModel']
type Option = Schemas['Option']

export function Setup() {
  return (
    <>
      <h1>Welcome. Who are we looking for?</h1>
      <p className="sub">Job Buddy filters every posting against these answers. They stay on this computer, and you can change them any time in Settings. Only the first three sections really matter to start.</p>
      <ProfileForm first />
    </>
  )
}

export function ProfileForm({ first, flash }: { first?: boolean; flash?: Flash }) {
  const q = useProfile()
  if (!q.data) return <Loading error={q.error} />
  return <Form initial={q.data.profile} options={q.data.options} first={first} flash={flash} />
}

function Form({ initial, options: o, first, flash }: {
  initial: Profile; options: Schemas['ProfileOptions']; first?: boolean; flash?: Flash
}) {
  const save = useSaveProfile()
  const start = useStartJob()
  const navigate = useNavigate()
  const [p, setP] = useState<Profile>(initial)
  const set = (patch: Partial<Profile>) => setP((cur) => ({ ...cur, ...patch }))
  const roles = (patch: Partial<Profile['roles']>) => set({ roles: { ...p.roles, ...patch } })
  const markets = (patch: Partial<Profile['markets']>) => set({ markets: { ...p.markets, ...patch } })
  // A newly added country starts at a middle weight; 0 would rank it as if you didn't care.
  const withWeights = (codes: string[]) => ({ ...Object.fromEntries(codes.map((c) => [c, 25])), ...p.markets.weights })
  const countryName = (c: string) => o.countries.find((x) => x.id === c)?.label ?? c
  const ranked = [...new Set([p.home_country, ...(p.markets.relocate ?? [])])].filter((c): c is string => !!c)
  const done = save.data && !save.isPending

  const submit = () => {
    // Weights only for countries still on the list.
    const weights = Object.fromEntries(ranked.map((c) => [c, p.markets.weights?.[c] ?? 0]))
    save.mutate({ ...p, markets: { ...p.markets, weights } }, {
      onSuccess: () => {
        if (String(p.values_flags) !== String(initial.values_flags)) localStorage.removeItem(HIDE_KEY)
        flash?.({ text: 'Profile saved' })
        if (first) navigate('/runs')
      },
      onError: (e) => flash?.({ text: e.message, bad: true }),
    })
  }

  return (
    <div className="card form">
      <section>
        <h2>Where you are</h2>
        <label><span>Country you live in</span>
          <select value={p.home_country} onChange={(e) => set({
            home_country: e.target.value,
            markets: { ...p.markets, weights: withWeights([e.target.value]), relocate: p.markets.relocate?.filter((c) => c !== e.target.value) },
          })}>
            <option value="">Choose…</option>
            {o.countries.map((c) => <option key={c.id} value={c.id}>{c.label}</option>)}
          </select>
        </label>
        <Field label="Citizenships" hint="used for jobs reserved to certain nationals">
          <AddPicker options={o.countries} value={p.citizenships} onChange={(citizenships) => set({ citizenships })} />
        </Field>
        <label><span>Current employer</span>
          <input type="text" value={p.current_employer} onChange={(e) => set({ current_employer: e.target.value })} />
          <span className="muted small">its postings are hidden</span>
        </label>
      </section>

      <section>
        <h2>Where you'd work</h2>
        <Field label="Countries you'd move to" hint="on-site and hybrid jobs elsewhere are filtered out; remote jobs open to your country always count">
          <AddPicker options={o.countries.filter((c) => c.id !== p.home_country)} value={p.markets.relocate} onChange={(relocate) => markets({ relocate, weights: withWeights(relocate) })} />
        </Field>
        <Field label="How much each place counts in the ranking">
          <div className="weights">
            {ranked.map((c) => (
              <Weight key={c} label={countryName(c)} value={p.markets.weights?.[c] ?? 0}
                onChange={(n) => markets({ weights: { ...p.markets.weights, [c]: n } })} />
            ))}
            <Weight label="Remote" value={p.markets.remote ?? 20} onChange={(remote) => markets({ remote })} />
          </div>
        </Field>
        <Check label="Keep remote jobs that don't say from where" checked={p.markets.remote_unclear} onChange={(remote_unclear) => markets({ remote_unclear })} />
      </section>

      <section>
        <h2>What you do</h2>
        <Field label="Focus areas"><Toggle options={o.focus} value={p.roles.focus} onChange={(focus) => roles({
          focus, require_focus_content: focus.includes(p.roles.require_focus_content ?? '') ? p.roles.require_focus_content : '' })} /></Field>
        <label><span>The advert must be about</span>
          <select value={p.roles.require_focus_content} onChange={(e) => roles({ require_focus_content: e.target.value })}>
            <option value="">anything with a matching title</option>
            {o.focus.filter((f) => p.roles.focus?.includes(f.id)).map((f) => <option key={f.id} value={f.id}>{f.label}</option>)}
          </select>
        </label>
        <Field label="Technologies you work in"><Toggle options={o.stacks} value={p.stack.primary}
          onChange={(primary) => set({ stack: { primary, avoid: p.stack.avoid?.filter((x) => !primary.includes(x)) } })} /></Field>
        <Field label="Technologies to avoid"><Toggle options={o.stacks.filter((s) => !p.stack.primary?.includes(s.id))} value={p.stack.avoid}
          onChange={(avoid) => set({ stack: { ...p.stack, avoid } })} /></Field>
        <Field label="Leave out titles containing"><Toggle options={o.title_words} value={p.roles.exclude_title_words} onChange={(exclude_title_words) => roles({ exclude_title_words })} /></Field>
        <Check label="Leave out junior roles and internships" checked={p.roles.exclude_junior} onChange={(exclude_junior) => roles({ exclude_junior })} />
        <Check label="Leave out people-management roles" checked={p.roles.exclude_management} onChange={(exclude_management) => roles({ exclude_management })} />
        <Check label="I have a PhD" checked={p.roles.phd} onChange={(phd) => roles({ phd })} />
      </section>

      <section>
        <h2>Languages</h2>
        <Field label="You can read adverts in"><Toggle options={o.languages} value={p.languages.read} onChange={(read) => set({ languages: { ...p.languages, read } })} /></Field>
        <Field label="You can work in" hint="jobs requiring another language are filtered out"><Toggle options={o.languages} value={p.languages.work} onChange={(work) => set({ languages: { ...p.languages, work } })} /></Field>
      </section>

      <section>
        <h2>Flag these industries</h2>
        <p className="muted small">Never dropped silently: matches get a tag and are hidden until you show them.</p>
        <Toggle options={o.values} value={p.values_flags} onChange={(values_flags) => set({ values_flags })} />
      </section>

      <section>
        <h2>Skills you have</h2>
        <p className="muted small">Used for the skill match and for “what to learn next”.</p>
        {[...new Set(o.skills.map((s) => s.group))].map((g) => (
          <Field key={g} label={g ?? ''}><Toggle options={o.skills.filter((s) => s.group === g)} value={p.skills} onChange={(skills) => set({ skills })} /></Field>
        ))}
      </section>

      <section>
        <h2>Fine-tuning</h2>
        <Words label="Rank higher when an advert mentions" value={p.interests} onChange={(interests) => set({ interests })} />
        <Words label="Rank lower when it mentions" value={p.disinterests} onChange={(disinterests) => set({ disinterests })} />
        <Words label="Companies to hide" value={p.hidden_employers} onChange={(hidden_employers) => set({ hidden_employers })} />
        <Words label="Job sites to ignore" value={p.blocked_sites} onChange={(blocked_sites) => set({ blocked_sites })} />
      </section>

      <section>
        <h2>Past applications</h2>
        <label><span>Spreadsheet (.xlsx or .csv)</span>
          <input type="text" style={{ width: 'min(100%, 480px)' }} placeholder="/home/you/applications.xlsx" value={p.history_file} onChange={(e) => set({ history_file: e.target.value })} />
          <span className="muted small">optional; read in place, so companies show how it went last time</span>
        </label>
        <label><span>After a rejection, wait</span>
          <input type="number" min={0} max={3650} style={{ width: 90 }} value={p.reapply_after_days} onChange={(e) => set({ reapply_after_days: Number(e.target.value) })} />
          <span className="muted small">days before suggesting that company again</span>
        </label>
      </section>

      <section>
        <h2>About you</h2>
        <p className="muted small">Your background in your own words (paste your CV without contact details). Only the AI judge reads it, and only if you turn it on.</p>
        <textarea rows={8} aria-label="About you" maxLength={40000} value={p.about} onChange={(e) => set({ about: e.target.value })} />
      </section>

      <div className="sticky-save">
        <button type="button" className="primary" disabled={save.isPending || !p.home_country} onClick={submit}>{first ? 'Save and continue' : 'Save'}</button>
        {!p.home_country && <span className="muted small">Choose the country you live in first.</span>}
        {save.isError && <Badge tone="bad">{save.error.message}</Badge>}
        {done && save.data.history_problem && <Badge tone="bad">{save.data.history_problem}</Badge>}
        {done && !first && (start.isSuccess
          ? <span className="small">Re-checking in the background. <Link to="/runs">Progress →</Link></span>
          : (save.data.stored_postings ?? 0) > 0 && (
            <button type="button" onClick={() => start.mutate({ kind: 'refilter' })}>Apply to the {(save.data.stored_postings ?? 0).toLocaleString()} stored postings</button>
          ))}
        {start.isError && <Badge tone="bad">{start.error.message}</Badge>}
      </div>
    </div>
  )
}

// ---------------------------------------------------------------- inputs
const Field = ({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) => (
  <div className="field-col" role="group" aria-label={label}>
    <span>{label}{hint && <span className="muted small"> · {hint}</span>}</span>
    {children}
  </div>
)

const Check = ({ label, checked, onChange }: { label: string; checked?: boolean; onChange: (v: boolean) => void }) => (
  <label><input type="checkbox" checked={!!checked} onChange={(e) => onChange(e.target.checked)} />{label}</label>
)

const Weight = ({ label, value, onChange }: { label: string; value: number; onChange: (n: number) => void }) => (
  <label><span>{label}</span><input type="range" min={0} max={50} step={5} value={value} onChange={(e) => onChange(Number(e.target.value))} /><span className="small">{value}</span></label>
)

function Toggle({ options, value = [], onChange }: { options: Option[]; value?: string[]; onChange: (v: string[]) => void }) {
  return (
    <div className="picks">
      {options.map((x) => {
        const on = value.includes(x.id)
        return (
          <button key={x.id} type="button" className="pick" aria-pressed={on}
            onClick={() => onChange(on ? value.filter((v) => v !== x.id) : [...value, x.id])}>{x.label}</button>
        )
      })}
    </div>
  )
}

/** For long lists: chosen items as removable chips, plus an "Add…" menu. */
function AddPicker({ options, value = [], onChange }: { options: Option[]; value?: string[]; onChange: (v: string[]) => void }) {
  return (
    <div className="picks">
      {value.map((id) => (
        <button key={id} type="button" className="pick" aria-pressed="true" title="Remove" onClick={() => onChange(value.filter((v) => v !== id))}>
          {options.find((x) => x.id === id)?.label ?? id} ✕
        </button>
      ))}
      <select aria-label="Add" value="" onChange={(e) => e.target.value && onChange([...value, e.target.value])}>
        <option value="">Add…</option>
        {options.filter((x) => !value.includes(x.id)).map((x) => <option key={x.id} value={x.id}>{x.label}</option>)}
      </select>
    </div>
  )
}

/** A comma-separated list, parsed when you leave the field so typing a comma isn't fought. */
function Words({ label, value = [], onChange }: { label: string; value?: string[]; onChange: (v: string[]) => void }) {
  const [text, setText] = useState(value.join(', '))
  return (
    <div className="field-col">
      <span>{label} <span className="muted small">· separate with commas</span></span>
      <textarea rows={2} aria-label={label} value={text} onChange={(e) => {
        setText(e.target.value)
        onChange([...new Set(e.target.value.split(',').map((s) => s.trim()).filter(Boolean))])
      }} />
    </div>
  )
}
