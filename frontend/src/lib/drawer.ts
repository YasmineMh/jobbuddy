/**
 * The side panel's state lives in the URL (?job=123 or ?company=45), so the back button closes
 * it, a reload keeps it open, and any page can open it without shared component state.
 */
import { useCallback } from 'react'
import { useSearchParams } from 'react-router'

export function useDrawer() {
  const [params, setParams] = useSearchParams()
  const job = Number(params.get('job')) || null
  const company = Number(params.get('company')) || null

  const open = useCallback(
    (kind: 'job' | 'company', id: number) =>
      setParams((p) => {
        const n = new URLSearchParams(p)
        n.delete('job')
        n.delete('company')
        n.set(kind, String(id))
        return n
      }),
    [setParams],
  )
  const close = useCallback(
    () =>
      setParams((p) => {
        const n = new URLSearchParams(p)
        n.delete('job')
        n.delete('company')
        return n
      }),
    [setParams],
  )
  return {
    job,
    company,
    isOpen: job !== null || company !== null,
    openJob: (id: number) => open('job', id),
    openCompany: (id: number) => open('company', id),
    close,
  }
}
