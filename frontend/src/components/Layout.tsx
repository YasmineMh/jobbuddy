import { useLayoutEffect, useRef } from 'react'
import { Navigate, NavLink, Outlet, useLocation } from 'react-router'
import { useMetaQuery } from '../api/queries'
import { MetaContext } from '../lib/meta'
import { Loading } from './Bits'
import { Drawer } from './Drawer'
import { TooltipLayer } from './Tooltip'

const TABS: [string, string][] = [
  ['/', 'Overview'], ['/jobs', 'Jobs'], ['/targets', 'Targets'], ['/companies', 'Companies'],
  ['/skills', 'Skills'], ['/history', 'My history'], ['/runs', 'Runs'], ['/settings', 'Settings'],
]

function toggleTheme() {
  const dark = matchMedia('(prefers-color-scheme: dark)').matches
  const cur = document.documentElement.dataset.theme || (dark ? 'dark' : 'light')
  const next = cur === 'dark' ? 'light' : 'dark'
  document.documentElement.dataset.theme = next
  localStorage.setItem('jobbuddy-theme', next)
}

export function Layout() {
  const top = useRef<HTMLElement>(null)
  const meta = useMetaQuery()
  const { pathname } = useLocation()
  const firstRun = meta.data?.configured === false
  // Keep the side panel exactly under the sticky header, whatever its wrapped height.
  useLayoutEffect(() => {
    const sync = () => top.current && document.documentElement.style.setProperty('--top-h', `${top.current.offsetHeight}px`)
    sync()
    addEventListener('resize', sync)
    return () => removeEventListener('resize', sync)
  }, [])
  return (
    <>
      <header className="top" ref={top}>
        <div className="brand"><span className="dot" />Job Buddy</div>
        <nav className="tabs" aria-label="Sections">
          {!firstRun && TABS.map(([to, label]) => (
            <NavLink key={to} to={to} end={to === '/'} className={({ isActive }) => (isActive ? 'active' : '')}>{label}</NavLink>
          ))}
        </nav>
        <div className="spacer" />
        <button type="button" className="ghost" title="Toggle light/dark" aria-label="Toggle light/dark theme" onClick={toggleTheme}>◐</button>
      </header>
      {!meta.data ? <main><Loading error={meta.error} /></main> : (
        <MetaContext value={meta.data}>
          <main>{firstRun && pathname !== '/setup' ? <Navigate to="/setup" replace /> : <Outlet />}</main>
          <Drawer />
          <TooltipLayer />
        </MetaContext>
      )}
    </>
  )
}
