/** Small, dependency-free charts: thin marks, rounded data-ends, hover tooltips, a table view. */
import type { ReactNode } from 'react'
import { fmt, pct } from '../lib/format'
import { tipProps } from '../lib/tooltip'

const niceMax = (v: number) => {
  if (v <= 5) return 5
  const p = 10 ** Math.floor(Math.log10(v))
  return Math.ceil(v / p) * p
}

/** Bar path with a 4px rounded top, square at the baseline. */
function roundedTop(x: number, y: number, w: number, h: number, r: number) {
  r = Math.min(r, w / 2, h)
  return `M${x},${y + h}V${y + r}Q${x},${y} ${x + r},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${y + h}Z`
}

export type Column = { label: string; value: number; tip: ReactNode }

/** Vertical bars over time, one series. */
export function ColumnChart({ data, height = 190, color = 'var(--series-1)' }: { data: Column[]; height?: number; color?: string }) {
  const W = 640, H = height, L = 34, B = 22, T = 10, R = 6
  const max = niceMax(Math.max(1, ...data.map((d) => d.value)))
  const pw = W - L - R, ph = H - T - B, bw = pw / Math.max(1, data.length)
  const every = Math.ceil(data.length / 8)
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="chart" role="img">
      {[0, 1, 2, 3, 4].map((i) => {
        const y = T + ph - (ph * i) / 4
        return (
          <g key={i}>
            <line x1={L} x2={W - R} y1={y} y2={y} className={i ? 'gridline' : 'axis'} />
            <text x={L - 6} y={y + 3.5} textAnchor="end">{Math.round((max * i) / 4)}</text>
          </g>
        )
      })}
      {data.map((d, i) => {
        const bh = (ph * d.value) / max
        const x = L + i * bw + Math.max(1, bw * 0.12), w = Math.max(2, bw * 0.76)
        return (
          <g key={i}>
            {bh > 0 && <path d={roundedTop(x, T + ph - bh, w, bh, 4)} fill={color} className="mark" />}
            <rect x={L + i * bw} y={T} width={bw} height={ph} className="hit" {...tipProps(d.tip)} />
            {i % every === 0 && (
              <text x={L + i * bw + bw / 2} y={H - 6} textAnchor="middle">{d.label}</text>
            )}
          </g>
        )
      })}
    </svg>
  )
}

export type Bar = { label: string; value: number; tip: ReactNode; color?: string; onClick?: () => void }

/** Horizontal bars in HTML, so text stays at UI size at any width. */
export function BarList({ data, valueFmt = fmt, labelW = 190, max }: {
  data: Bar[]; valueFmt?: (v: number) => string; labelW?: number; max?: number
}) {
  const m = max ?? Math.max(1e-9, ...data.map((d) => d.value))
  return (
    <div className="bars" style={{ ['--label-w' as string]: `${labelW}px` }} role="img">
      {data.map((d) => (
        <div key={d.label} className={'bar-row' + (d.onClick ? ' clickable' : '')} onClick={d.onClick} {...tipProps(d.tip)}>
          <span className="bar-label" title={d.label}>{d.label}</span>
          <span className="bar-track">
            <i style={{ width: `${Math.max(0.4, (100 * d.value) / m)}%`, background: d.color || 'var(--series-1)' }} />
          </span>
          <span className="bar-value">{valueFmt(d.value)}</span>
        </div>
      ))}
    </div>
  )
}

/** Tiny single-series line for small multiples (shared scale via `max`). */
export function Sparkline({ values, labels, color = 'var(--series-1)', max }: {
  values: number[]; labels: string[]; color?: string; max?: number
}) {
  const w = 300, h = 64, P = 6, n = values.length
  const m = max ?? Math.max(0.05, ...values)
  const xs = (i: number) => P + (n === 1 ? (w - 2 * P) / 2 : (i * (w - 2 * P)) / (n - 1))
  const ys = (v: number) => h - P - (v / m) * (h - 2 * P)
  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="chart spark" preserveAspectRatio="none">
      <line x1={P} x2={w - P} y1={h - P} y2={h - P} className="axis" />
      <polyline points={values.map((v, i) => `${xs(i)},${ys(v)}`).join(' ')} fill="none" stroke={color}
        strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />
      {values.map((v, i) => (
        <rect key={i} x={xs(i) - w / n / 2} y={0} width={w / n} height={h} className="hit"
          {...tipProps(<><b>{labels[i]}</b><br />{pct(v)} of matching roles</>)} />
      ))}
    </svg>
  )
}

/** Every chart has its numbers available as a table. */
export function TableView({ cols, rows }: { cols: string[]; rows: (string | number | null)[][] }) {
  return (
    <details className="tableview">
      <summary>Show as table</summary>
      <table className="data">
        <thead><tr>{cols.map((c) => <th key={c}>{c}</th>)}</tr></thead>
        <tbody>{rows.map((r, i) => <tr key={i}>{r.map((c, j) => <td key={j}>{c ?? '—'}</td>)}</tr>)}</tbody>
      </table>
    </details>
  )
}
