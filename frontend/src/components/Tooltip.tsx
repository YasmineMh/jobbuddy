import { useLayoutEffect, useRef, useSyncExternalStore } from 'react'
import { getTip, listeners } from '../lib/tooltip'

export function TooltipLayer() {
  const s = useSyncExternalStore(
    (l) => (listeners.add(l), () => listeners.delete(l)),
    getTip,
  )
  const ref = useRef<HTMLDivElement>(null)
  useLayoutEffect(() => {
    const el = ref.current
    if (!el || !s) return
    el.style.left = `${Math.min(s.x + 14, innerWidth - el.offsetWidth - 8)}px`
    el.style.top = `${Math.min(s.y + 14, innerHeight - el.offsetHeight - 8)}px`
  })
  if (!s) return null
  return (
    <div className="tip" role="tooltip" ref={ref}>
      {s.content}
    </div>
  )
}
