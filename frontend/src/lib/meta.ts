/** Facts about this install (home country, labels, value tags), loaded once by Layout. */
import { createContext, useContext } from 'react'
import type { Schemas } from '../api/client'

export type Meta = Schemas['Meta']
export const MetaContext = createContext<Meta | null>(null)

export function useMeta(): Meta {
  const m = useContext(MetaContext)
  if (!m) throw new Error('useMeta outside Layout')
  return m
}

export const pairs = (options: { id: string; label: string }[]): [string, string][] => options.map((o) => [o.id, o.label])

/** Country code -> name, for the countries in the profile. */
export const useCountries = (): Record<string, string> => Object.fromEntries(pairs(useMeta().countries))

export function useValueLabel() {
  const tags = useMeta().values_tags
  return (id: string) => tags.find((t) => t.id === id)?.label ?? id.replace('_', ' ')
}
