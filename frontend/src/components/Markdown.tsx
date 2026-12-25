/**
 * Minimal markdown for our own digests: headings, tables, lists, bold, italics, code, links.
 * Builds React elements (never innerHTML), so text from postings can't inject markup, and only
 * http(s) links become links.
 */
import type { ReactNode } from 'react'

const TOKEN = /\*\*(.+?)\*\*|`(.+?)`|\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)|(?<![\w])_(.+?)_(?![\w])/g

function inline(text: string): ReactNode[] {
  const out: ReactNode[] = []
  let last = 0
  for (const m of text.matchAll(TOKEN)) {
    if (m.index > last) out.push(text.slice(last, m.index))
    const k = m.index
    if (m[1] !== undefined) out.push(<b key={k}>{inline(m[1])}</b>)
    else if (m[2] !== undefined) out.push(<code key={k}>{m[2]}</code>)
    else if (m[3] !== undefined) out.push(<a key={k} href={m[4]} target="_blank" rel="noopener noreferrer">{inline(m[3])}</a>)
    else if (m[5] !== undefined) out.push(<i key={k}>{inline(m[5])}</i>)
    last = k + m[0].length
  }
  if (last < text.length) out.push(text.slice(last))
  return out
}

const cells = (row: string) => row.split('|').slice(1, -1).map((c) => c.trim())

export function Markdown({ src }: { src: string }) {
  const lines = src.split('\n')
  const blocks: ReactNode[] = []
  let i = 0
  while (i < lines.length) {
    const l = lines[i]
    const h = l.match(/^(#{1,3}) (.*)$/)
    if (h) {
      const level = h[1].length
      const content = inline(h[2])
      blocks.push(level === 1 ? <h1 key={i}>{content}</h1> : level === 2 ? <h2 key={i}>{content}</h2> : <h3 key={i}>{content}</h3>)
      i++
    } else if (l.startsWith('|')) {
      const start = i
      const rows: string[] = []
      while (i < lines.length && lines[i].startsWith('|')) rows.push(lines[i++])
      blocks.push(
        <div className="table-wrap" key={start}>
          <table>
            <thead><tr>{cells(rows[0]).map((c, j) => <th key={j}>{inline(c)}</th>)}</tr></thead>
            <tbody>{rows.slice(2).map((r, ri) => <tr key={ri}>{cells(r).map((c, j) => <td key={j}>{inline(c)}</td>)}</tr>)}</tbody>
          </table>
        </div>,
      )
    } else if (l.startsWith('- ')) {
      const start = i
      const items: string[] = []
      while (i < lines.length && lines[i].startsWith('- ')) items.push(lines[i++].slice(2))
      blocks.push(<ul key={start}>{items.map((t, j) => <li key={j}>{inline(t)}</li>)}</ul>)
    } else {
      if (l.trim()) blocks.push(<p key={i}>{inline(l)}</p>)
      i++
    }
  }
  return <div className="md">{blocks}</div>
}
