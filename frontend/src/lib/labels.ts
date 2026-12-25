/** Display labels for the codes the back end stores. Badge classes: good / warn / bad / info / plain. */
export type Tone = 'good' | 'warn' | 'bad' | 'info' | 'plain'

export const HISTORY_TAGS: [string, string][] = [
  ['rejected', 'Rejected me'],
  ['interviewed', 'Interviewed, not hired'],
  ['applied', 'Applied, no answer'],
  ['offer', 'Offer'],
]

export const OUTCOME: Record<string, [Tone, string]> = {
  offer: ['good', 'offer'],
  interviewed: ['warn', 'interviewed, not hired'],
  rejected: ['bad', 'rejected you'],
  applied: ['plain', 'applied, no answer'],
}

/** Order of the access toggles; the labels come from the server (they name your home country). */
export const ACCESS_IDS = ['home', 'remote_ok', 'remote_check', 'relocate_sponsor', 'relocate_unclear', 'blocked']
export const ACCESS_TONE: Record<string, Tone> = {
  home: 'good',
  remote_ok: 'good',
  remote_check: 'warn',
  relocate_sponsor: 'info',
  relocate_unclear: 'plain',
  blocked: 'bad',
}

export const VISA_LABEL: Record<string, string> = {
  offered: 'Sponsorship / relocation offered',
  none: 'No visa sponsorship',
  local_only: 'Must already have work rights there',
  clearance: 'Security clearance required',
  unstated: 'Not mentioned',
  unknown: 'Unknown — no description stored',
}

export const EMPLOYER: Record<string, [Tone, string]> = {
  direct: ['plain', 'Direct employer'],
  consultancy: ['warn', 'IT services / consulting'],
  recruiter: ['warn', 'Recruiter / agency'],
  unknown: ['plain', 'Unknown'],
}
export const employerOf = (t: string | null | undefined) => EMPLOYER[t || 'unknown'] ?? EMPLOYER.unknown

export const SHAPE: Record<string, string> = {
  application: 'Application / backend',
  platform: 'Platform / MLOps',
  research: 'Research',
}

export const MODE_LABEL: Record<string, string> = {
  remote: 'Remote',
  hybrid: 'Hybrid',
  onsite: 'On-site',
  unknown: '—',
}

export const AI: Record<string, [Tone, string]> = {
  apply: ['good', 'AI: apply'],
  maybe: ['warn', 'AI: maybe'],
  skip: ['bad', 'AI: skip'],
}

export const ACTION: Record<string, [Tone, string]> = {
  'apply now': ['good', 'Apply now'],
  watch: ['info', 'Watch'],
  wait: ['warn', 'Wait'],
}

const SCOPE: Record<string, string> = {
  worldwide: 'worldwide', europe: 'Europe', eu: 'EU', emea: 'EMEA', dach: 'DACH',
  unspecified: 'region not stated', elsewhere: 'outside your markets',
}

/** "eu,FR" -> "EU, France". The server stores where a remote job may be done from, comma-separated. */
export function scopeLabel(scope: string | null | undefined, country: Record<string, string>) {
  return (scope ?? '').split(',').filter(Boolean).map((s) => SCOPE[s] ?? country[s] ?? s).join(', ')
}

export function workSetup(r: { work_mode?: string | null; remote_scope?: string | null }, country: Record<string, string>) {
  const mode = MODE_LABEL[r.work_mode ?? ''] ?? '—'
  return r.work_mode === 'remote' && r.remote_scope ? `${mode} · ${scopeLabel(r.remote_scope, country)}` : mode
}
