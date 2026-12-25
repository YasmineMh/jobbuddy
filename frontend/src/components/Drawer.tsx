/**
 * Detail panel. Wide screens: beside the page (the page narrows, nothing is covered).
 * Narrow screens: a full-screen sheet over a backdrop. Esc closes; focus moves in and back out.
 */
import { useEffect, useRef } from 'react'
import { useDrawer } from '../lib/drawer'
import { CompanyPanel } from './CompanyPanel'
import { JobPanel } from './JobPanel'

export function Drawer() {
  const d = useDrawer()
  const ref = useRef<HTMLElement>(null)
  const closeBtn = useRef<HTMLButtonElement>(null)
  const returnTo = useRef<Element | null>(null)
  const { isOpen, close } = d

  useEffect(() => {
    document.body.classList.toggle('drawer-open', isOpen)
    if (isOpen) {
      if (!returnTo.current) returnTo.current = document.activeElement
      closeBtn.current?.focus({ preventScroll: true })
      ref.current?.scrollTo({ top: 0 })
      if (matchMedia('(min-width: 1180px)').matches) document.querySelector('tr.sel')?.scrollIntoView({ block: 'nearest' })
    } else if (returnTo.current) {
      ;(returnTo.current as HTMLElement).focus?.({ preventScroll: true })
      returnTo.current = null
    }
  }, [isOpen, d.job, d.company])

  useEffect(() => {
    if (!isOpen) return
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && close()
    addEventListener('keydown', onKey)
    return () => removeEventListener('keydown', onKey)
  }, [isOpen, close])

  if (!isOpen) return null
  return (
    <>
      <div className="drawer-backdrop" aria-hidden="true" onClick={close} />
      <aside className="drawer" aria-label="Details" ref={ref}>
        <button type="button" className="close ghost" aria-label="Close" onClick={close} ref={closeBtn}>✕</button>
        {d.job !== null && <JobPanel key={`j${d.job}`} id={d.job} />}
        {d.company !== null && <CompanyPanel key={`c${d.company}`} id={d.company} />}
      </aside>
    </>
  )
}
