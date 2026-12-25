/** One floating tooltip for the whole app; charts call tip.show(event, content) on hover. */
import type { MouseEvent, ReactNode } from 'react'

type State = { content: ReactNode; x: number; y: number } | null
let state: State = null
export const getTip = () => state
export const listeners = new Set<() => void>()
const emit = () => listeners.forEach((l) => l())

export const tip = {
  show(e: MouseEvent, content: ReactNode) {
    state = { content, x: e.clientX, y: e.clientY }
    emit()
  },
  hide() {
    if (state) {
      state = null
      emit()
    }
  },
}

/** Props to spread on any element that should show a tooltip. */
export const tipProps = (content: ReactNode) => ({
  onMouseMove: (e: MouseEvent) => tip.show(e, content),
  onMouseLeave: () => tip.hide(),
})
