/**
 * One hook per endpoint. Pages use these, never fetch() directly, so caching, refetching and
 * invalidation after a write are handled in one place.
 */
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { client, unwrap, type Schemas } from './client'
import type { paths } from './schema'

export type JobsQuery = NonNullable<paths['/api/jobs']['get']['parameters']['query']>
export type JobRow = Schemas['JobRow']
export type JobDetail = Schemas['JobDetail']
export type CompanyRow = Schemas['CompanyRow']
export type CompanyDetail = Schemas['CompanyDetail']
export type Target = Schemas['Target']
export type AiAnswer = Schemas['AiAnswer']
export type SkillStat = Schemas['SkillStat']
export type Application = Schemas['Application']

export const keys = {
  overview: ['overview'] as const,
  jobs: (q: JobsQuery) => ['jobs', q] as const,
  job: (id: number) => ['job', id] as const,
  companies: (q: object) => ['companies', q] as const,
  company: (id: number) => ['company', id] as const,
  targets: ['targets'] as const,
  skills: ['skills'] as const,
  history: ['history'] as const,
  runs: ['runs'] as const,
  settings: ['settings'] as const,
  meta: ['meta'] as const,
  profile: ['profile'] as const,
}

export const useOverview = () =>
  useQuery({
    queryKey: keys.overview,
    queryFn: () => unwrap(client.GET('/api/overview', { params: { query: { weeks: 20, days: 90 } } })),
  })

export const useJobs = (q: JobsQuery) =>
  useQuery({
    queryKey: keys.jobs(q),
    queryFn: () => unwrap(client.GET('/api/jobs', { params: { query: q } })),
    placeholderData: keepPreviousData,
  })

export const useJob = (id: number | null) =>
  useQuery({
    queryKey: keys.job(id ?? 0),
    queryFn: () => unwrap(client.GET('/api/jobs/{pid}', { params: { path: { pid: id! } } })),
    enabled: id !== null,
  })

export type CompaniesQuery = NonNullable<paths['/api/companies']['get']['parameters']['query']>
export const useCompanies = (q: CompaniesQuery) =>
  useQuery({
    queryKey: keys.companies(q),
    queryFn: () => unwrap(client.GET('/api/companies', { params: { query: q } })),
    placeholderData: keepPreviousData,
  })

export const useCompany = (id: number | null) =>
  useQuery({
    queryKey: keys.company(id ?? 0),
    queryFn: () => unwrap(client.GET('/api/companies/{cid}', { params: { path: { cid: id! } } })),
    enabled: id !== null,
  })

export const useTargets = () =>
  useQuery({
    queryKey: keys.targets,
    queryFn: () => unwrap(client.GET('/api/targets', { params: { query: { days: 365 } } })),
  })

export const useSkills = () =>
  useQuery({ queryKey: keys.skills, queryFn: () => unwrap(client.GET('/api/skills')) })

export const useHistory = () =>
  useQuery({ queryKey: keys.history, queryFn: () => unwrap(client.GET('/api/history')) })

/** Polls every 3 s while a background job is running. */
export const useRuns = () =>
  useQuery({
    queryKey: keys.runs,
    queryFn: () => unwrap(client.GET('/api/runs')),
    refetchInterval: (q) => (q.state.data?.job?.running ? 3000 : false),
  })

export const useSettings = () =>
  useQuery({ queryKey: keys.settings, queryFn: () => unwrap(client.GET('/api/settings')) })

/** Labels that depend on the profile. Refetched when the profile is saved. */
export const useMetaQuery = () =>
  useQuery({ queryKey: keys.meta, queryFn: () => unwrap(client.GET('/api/meta')), staleTime: Infinity })

export const useProfile = () =>
  useQuery({ queryKey: keys.profile, queryFn: () => unwrap(client.GET('/api/profile')) })

/** Labels, ranking and hidden companies all follow the profile: refetch everything after a save. */
export function useSaveProfile() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: Schemas['ProfileModel']) => unwrap(client.POST('/api/profile', { body })),
    onSuccess: () => qc.invalidateQueries(),
  })
}

export function useUpdateJob() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, ...body }: { id: number } & Schemas['JobUpdate']) =>
      unwrap(client.POST('/api/jobs/{pid}', { params: { path: { pid: id } }, body })),
    onSuccess: (_d, v) => {
      qc.invalidateQueries({ queryKey: ['jobs'] })
      qc.invalidateQueries({ queryKey: keys.job(v.id) })
      qc.invalidateQueries({ queryKey: keys.overview })
    },
  })
}

export function useUpdateCompany() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, ...body }: { id: number } & Schemas['CompanyUpdate']) =>
      unwrap(client.POST('/api/companies/{cid}', { params: { path: { cid: id } }, body })),
    onSuccess: (_d, v) => {
      qc.invalidateQueries({ queryKey: ['companies'] })
      qc.invalidateQueries({ queryKey: keys.company(v.id) })
      qc.invalidateQueries({ queryKey: keys.targets })
      qc.invalidateQueries({ queryKey: ['jobs'] })
    },
  })
}

export function useJudge() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: number) => unwrap(client.POST('/api/jobs/{pid}/judge', { params: { path: { pid: id } } })),
    onSuccess: (_d, id) => {
      qc.invalidateQueries({ queryKey: keys.job(id) })
      qc.invalidateQueries({ queryKey: ['jobs'] })
    },
  })
}

export function useStartJob() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: Schemas['StartJob']) => unwrap(client.POST('/api/run', { body })),
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.runs }),
  })
}

export function useSaveSettings() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: Schemas['SettingsSave']) => unwrap(client.POST('/api/settings', { body })),
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.settings }),
  })
}

export function useResetSettings() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: Schemas['SettingsReset']) => unwrap(client.POST('/api/settings/reset', { body })),
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.settings }),
  })
}

export async function fetchDigest(runId: number) {
  return unwrap(client.GET('/api/digest/{run_id}', { params: { path: { run_id: runId } } }))
}
