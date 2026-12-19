import { useEffect, useRef, useState, type KeyboardEvent } from 'react'
import {
  AlertTriangle,
  ArrowDown,
  ArrowRight,
  ArrowUp,
  BadgeCheck,
  Calculator,
  Check,
  ChevronLeft,
  ChevronRight,
  ClipboardCheck,
  FileSearch,
  FileText,
  Focus,
  Info,
  ListChecks,
  Maximize2,
  Minimize2,
  Minus,
  PencilLine,
  Plus,
  Search,
  Settings2,
  X,
} from 'lucide-react'
import { IconButton, StatusMark } from './Common'
import { amount, flagged, labels, plural, refText, type Bundle, type Line, type Report } from './domain'

export function Metrics({ report }: { report: Report }) {
  const { summary: s } = report
  const n = s.mismatches + s.review
  return (
    <section className="metrics panel" aria-label="Quote summary">
      <div className="metric totals">
        <span className="metric-name">
          <ClipboardCheck />
          Lines checked
        </span>
        <div className="metric-data">
          {s.checked}
          <span className={n ? 'tag flagged' : 'tag safe'}>
            {n ? (
              <>
                <AlertTriangle />
                {n} flagged
              </>
            ) : (
              <>
                <Check />
                {s.matches} matched
              </>
            )}
          </span>
          {!!s.excluded && <small>{s.excluded} excluded</small>}
        </div>
      </div>
      <div className="metric">
        <span className="metric-name">
          <FileText />
          Quoted total
        </span>
        <div className="metric-data">{s.quoted === null ? 'Withheld' : amount(s.quoted, report)}</div>
      </div>
      <div className="metric">
        <span className="metric-name">
          <Calculator />
          Calculated total
        </span>
        <div className="metric-data">{s.calculated === null ? 'Withheld' : amount(s.calculated, report)}</div>
      </div>
      <div className="metric net">
        <span className="metric-name">
          <span aria-hidden="true" className="delta">
            Δ
          </span>
          Net difference
        </span>
        <div className="metric-data">
          {s.difference === null ? 'Withheld' : amount(s.difference, report, true)}
          {s.mismatches > 0 && s.over !== null && (
            <span className="offsets">
              {Number(s.over) > 0 && (
                <small title="Quoted above calculated">
                  <ArrowUp />
                  {amount(s.over, report)}
                </small>
              )}
              {Number(s.under) < 0 && (
                <small title="Quoted below calculated">
                  <ArrowDown />
                  {amount(s.under!.replace(/^-/, ''), report)}
                </small>
              )}
            </span>
          )}
        </div>
      </div>
    </section>
  )
}

export function Warnings({
  data,
  configure,
  attach,
}: {
  data: Bundle
  configure: () => void
  attach: (file: File) => void
}) {
  const chooser = useRef<HTMLInputElement>(null)
  const { report, restored } = data
  const messages = [...report.warnings]
  const canAttach =
    restored && data.review.source.fingerprint && ['pdf', 'image'].includes(data.review.source.kind)
  if (restored)
    messages.unshift(
      canAttach
        ? 'Attach the original file to restore page previews. Saved decisions will stay in place.'
        : 'Restored from a saved review. Check the extracted table against your original file.',
    )
  const [expanded, setExpanded] = useState(false)
  if (!messages.length) return null
  return (
    <section className="alerts" aria-label="Document warnings">
      <div>
        <AlertTriangle aria-hidden="true" />
        <div>
          {(expanded ? messages : messages.slice(0, 1)).map((m) => (
            <p key={m}>{m}</p>
          ))}
          {messages.length > 1 && (
            <button className="text-btn" onClick={() => setExpanded(!expanded)}>
              {expanded ? 'Show less' : 'Show ' + (messages.length - 1) + ' more'}
            </button>
          )}
        </div>
      </div>
      {canAttach && (
        <>
          <input
            ref={chooser}
            hidden
            type="file"
            data-testid="original-file"
            accept=".pdf,.png,.jpeg,.jpg"
            onChange={(e) => {
              if (e.target.files?.[0]) attach(e.target.files[0])
              e.target.value = ''
            }}
          />
          <button className="text-btn" onClick={() => chooser.current?.click()}>
            <FileText />
            Attach original
          </button>
        </>
      )}
      <button className="text-btn" onClick={configure}>
        <Settings2 />
        {report.missing.length ? 'Map columns' : 'Review settings'}
      </button>
    </section>
  )
}

type PanelProps = { data: Bundle; active: number; select: (index: number) => void }
export function SourcePanel({
  data,
  active,
  select,
}: {
  data: Bundle
  active: number
  select: (index: number) => void
}) {
  const { review, previews, report } = data
  const { source } = review
  const row = report.rows[active]
  const [page, setPage] = useState(row.page)
  const [zoom, setZoom] = useState(100)
  const [big, setBig] = useState(false)
  const target = useRef<HTMLButtonElement>(null)
  const rawTarget = useRef<HTMLTableRowElement>(null)
  const viewer = useRef<HTMLDivElement>(null)
  const preview = previews[page - 1]
  function reveal() {
    const scroller = viewer.current
    const line = preview ? target.current : rawTarget.current
    if (!line || !scroller) return
    const rect = line.getBoundingClientRect(),
      box = scroller.getBoundingClientRect()
    if (rect.bottom > box.bottom - 25 || rect.top < box.top + (preview ? 22 : 54)) {
      scroller.scrollTop += rect.top - box.top - (box.height - rect.height) * 0.46
    }
  }
  useEffect(() => {
    setPage(row.page)
  }, [row.page, active])
  useEffect(() => {
    if (page !== row.page) return
    reveal()
    const observer = new ResizeObserver(reveal)
    if (viewer.current) observer.observe(viewer.current)
    return () => observer.disconnect()
  }, [active, page, zoom, big])
  useEffect(() => {
    if (!big) return
    const close = (e: globalThis.KeyboardEvent) => {
      if (e.key === 'Escape') setBig(false)
    }
    window.addEventListener('keydown', close)
    return () => window.removeEventListener('keydown', close)
  }, [big])
  function move(p: number) {
    setPage(p)
    if (viewer.current) viewer.current.scrollTop = 0
    const lines = report.rows.filter((r) => r.page === p)
    if (lines.length) select((lines.find(flagged) || lines[0]).index)
  }
  return (
    <section className={'source panel ' + (big ? 'large' : '')} aria-label="Source document">
      <div className="panel-toolbar">
        <h2>
          <FileSearch />
          {preview ? 'Source document' : 'Source table'}
        </h2>
        <div className="toolbar-actions">
          {preview && (
            <>
              <IconButton label="Zoom out" disabled={zoom <= 70} onClick={() => setZoom((z) => z - 15)}>
                <Minus />
              </IconButton>
              <button className="zoom" title="Reset zoom" onClick={() => setZoom(100)}>
                {zoom}%
              </button>
              <IconButton label="Zoom in" disabled={zoom >= 220} onClick={() => setZoom((z) => z + 15)}>
                <Plus />
              </IconButton>
              <span className="divider" />
            </>
          )}
          <IconButton label={big ? 'Collapse source' : 'Expand source'} onClick={() => setBig(!big)}>
            {big ? <Minimize2 /> : <Maximize2 />}
          </IconButton>
        </div>
      </div>
      <div ref={viewer} className={'viewer ' + (preview ? 'paper-view' : 'grid-view')}>
        {preview ? (
          <div className="paper" style={{ width: zoom + '%' }}>
            <img
              src={preview}
              onLoad={reveal}
              alt={'Page ' + page + ' of ' + source.filename}
              draggable={false}
            />
            {source.rows.map((r, i) => {
              if (r.page !== page || !r.bbox) return null
              const [x, y, x2, y2] = r.bbox
              return (
                <button
                  key={i}
                  ref={active === i ? target : undefined}
                  title={'Select line ' + (i + 1)}
                  className={'region ' + (i === active ? 'active ' : '') + report.rows[i].status}
                  onClick={() => select(i)}
                  aria-label={'Show line ' + (i + 1)}
                  aria-pressed={i === active}
                  style={{
                    left: x * 100 + '%',
                    top: y * 100 + '%',
                    width: (x2 - x) * 100 + '%',
                    height: (y2 - y) * 100 + '%',
                  }}
                />
              )
            })}
          </div>
        ) : (
          <table className="raw-table">
            <thead>
              <tr>
                <th scope="col">Row</th>
                {source.headers.map((h, i) => (
                  <th scope="col" key={i}>
                    {h || 'Column ' + (i + 1)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {source.rows.map((r, i) => (
                <tr
                  key={i}
                  ref={i === active ? rawTarget : undefined}
                  className={i === active ? 'selected' : ''}
                  onClick={() => select(i)}
                >
                  <td>
                    <button aria-label={'Show line ' + (i + 1)}>
                      {previews.length || source.pages > 1 ? 'P' + r.page + ' · ' : ''}
                      {r.line}
                    </button>
                  </td>
                  {source.headers.map((_, j) => (
                    <td key={j}>{r.cells[j] || '—'}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
      <div className="source-footer">
        {preview ? (
          <div className="page-nav">
            <IconButton label="Previous page" disabled={page <= 1} onClick={() => move(page - 1)}>
              <ChevronLeft />
            </IconButton>
            <span>
              Page <b>{page}</b> of {source.pages}
            </span>
            <IconButton label="Next page" disabled={page >= source.pages} onClick={() => move(page + 1)}>
              <ChevronRight />
            </IconButton>
          </div>
        ) : (
          <span>
            {source.sheet || 'Extracted cells'} · {plural(source.rows.length, 'row')}
          </span>
        )}
        <button
          className="text-btn"
          onClick={() => {
            setPage(row.page)
            requestAnimationFrame(reveal)
          }}
        >
          <Focus />
          Locate line {active + 1}
        </button>
      </div>
    </section>
  )
}

function LineDetail({
  data,
  row,
  edit,
  next,
}: {
  data: Bundle
  row: Line
  edit?: () => void
  next: () => void
}) {
  const { report, review } = data
  const raw = review.source.rows[row.index]
  const v = row.values,
    p = row.parsed
  const note = review.edits[row.index]?.note
  const canNext = report.rows.some((r) => flagged(r) && r.index !== row.index)
  return (
    <footer className={'line-detail ' + row.status} aria-label="Selected line">
      <div className="detail-heading">
        <div className="selected-title">
          <strong>{v.item || 'Missing item'}</strong>
          <StatusMark full status={row.status} />
        </div>
        {edit && (
          <button className="text-btn" onClick={edit}>
            <PencilLine />
            Edit line
          </button>
        )}
      </div>
      <div className="formula" aria-live="polite">
        {row.expected !== null ? (
          <>
            <span>
              {p.qty} <em>×</em> {amount(p.price, report, false, false, true)}
              {row.applied_discount && (
                <span>
                  {' '}
                  <em>less</em>{' '}
                  {row.applied_discount.endsWith('%')
                    ? row.applied_discount
                    : amount(row.applied_discount, report, false, false, true)}
                </span>
              )}{' '}
              <em>=</em> <b>{amount(row.expected, report)}</b>
            </span>
            <span className="quoted-detail">
              Quoted <b>{p.amount !== null ? amount(p.amount, report) : v.amount || '—'}</b>
            </span>
          </>
        ) : (
          <span>Check the original fields to calculate this line.</span>
        )}
      </div>
      {row.issues.some((issue) => !issue.startsWith('Quoted amount is')) && (
        <div className="line-hint">
          {row.issues.filter((issue) => !issue.startsWith('Quoted amount is')).join(' ')}
        </div>
      )}
      {note && <div className="line-hint note">{note}</div>}
      {!!row.changed.length && (
        <div className="line-hint">Edited fields · {row.changed.map((f) => labels[f]).join(', ')}</div>
      )}
      <div className="detail-footer">
        <span>
          {refText(row, review.source)}
          {v.sku ? ' · ' + v.sku : ''}
          {v.unit ? ' · ' + v.unit : ''}
          {raw.confidence !== null && <> · OCR {Math.round(raw.confidence * 100)}%</>}
          {review.edits[row.index]?.verified && <> · Verified</>}
        </span>
        {canNext && (
          <button className="text-btn" onClick={next}>
            Next flag <ArrowRight />
          </button>
        )}
      </div>
    </footer>
  )
}

export function LinePanel({ data, active, select, edit }: { edit?: () => void } & PanelProps) {
  const { report, review } = data
  const { summary: s, rows } = report
  const [filter, setFilter] = useState<'all' | 'flagged' | 'edited' | 'excluded'>('all')
  const [search, setSearch] = useState('')
  const [searching, setSearching] = useState(false)
  const query = search.trim().toLowerCase()
  const main = useRef<HTMLDivElement>(null)
  const current = useRef<HTMLTableRowElement>(null)
  const selected = rows[active]
  const visible = rows.filter(
    (r) =>
      (filter === 'all' ||
        (filter === 'flagged'
          ? flagged(r)
          : filter === 'excluded'
            ? r.status === 'excluded'
            : !!review.edits[r.index])) &&
      (!query ||
        Object.values(r.values).join(' ').toLowerCase().includes(query) ||
        String(r.index + 1) === query),
  )
  const count = s.mismatches + s.review
  const decisions = Object.keys(review.edits).length
  function reset() {
    setFilter('all')
    setSearch('')
    setSearching(false)
  }
  function next() {
    const target = rows.slice(active + 1).find(flagged) || rows.find(flagged)
    if (target) {
      if (!visible.includes(target)) reset()
      select(target.index)
    }
  }
  function key(e: KeyboardEvent<HTMLTableRowElement>, index: number) {
    if (e.key === ' ' || e.key === 'Enter') {
      e.preventDefault()
      select(visible[index].index)
    } else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault()
      const item = visible[index + (e.key === 'ArrowDown' ? 1 : -1)]
      if (item) {
        select(item.index)
        main.current
          ?.querySelector<HTMLTableRowElement>('[data-line="' + item.index + '"]')
          ?.focus({ preventScroll: true })
      }
    }
  }
  useEffect(() => {
    if (!visible.includes(selected)) reset()
  }, [active])
  useEffect(() => {
    const box = main.current,
      line = current.current
    if (!box || !line) return
    const reveal = () => {
      const b = box.getBoundingClientRect(),
        r = line.getBoundingClientRect()
      if (r.bottom > b.bottom || r.top < b.top + 34)
        box.scrollTop += r.top - b.top - (b.height - r.height) * 0.5
    }
    reveal()
    const observer = new ResizeObserver(reveal)
    observer.observe(box)
    return () => observer.disconnect()
  }, [active, filter, search])
  useEffect(() => {
    if (
      (!count && filter === 'flagged') ||
      (!decisions && filter === 'edited') ||
      (!s.excluded && filter === 'excluded')
    )
      setFilter('all')
  }, [count, decisions, s.excluded, filter])
  return (
    <section className="lines panel" aria-label="Line items">
      <div className="panel-toolbar">
        <h2>
          <ListChecks />
          Line items
        </h2>
        <div className="toolbar-actions line-actions">
          {searching ? (
            <label className="search-field">
              <Search />
              <input
                autoFocus
                aria-label="Search line items"
                placeholder="Search items or codes"
                value={search}
                onKeyDown={(e) => {
                  if (e.key === 'Escape') {
                    setSearching(false)
                    setSearch('')
                  }
                }}
                onChange={(e) => setSearch(e.target.value)}
              />
              <IconButton
                label="Close search"
                onClick={() => {
                  setSearching(false)
                  setSearch('')
                }}
              >
                <X />
              </IconButton>
            </label>
          ) : (
            <>
              <div className="filters">
                <button aria-pressed={filter === 'all'} onClick={() => setFilter('all')}>
                  All <b>{rows.length}</b>
                </button>
                <button
                  disabled={!count}
                  aria-pressed={filter === 'flagged'}
                  onClick={() => {
                    setFilter('flagged')
                    if (!flagged(selected)) select(rows.find(flagged)!.index)
                  }}
                >
                  Flagged <b>{count}</b>
                </button>
                {!!decisions && (
                  <button
                    aria-pressed={filter === 'edited'}
                    onClick={() => {
                      setFilter('edited')
                      select(+Object.keys(review.edits)[0])
                    }}
                  >
                    Reviewed <b>{decisions}</b>
                  </button>
                )}
                {!!s.excluded && (
                  <button
                    aria-pressed={filter === 'excluded'}
                    onClick={() => {
                      setFilter('excluded')
                      select(rows.find((r) => r.status === 'excluded')!.index)
                    }}
                  >
                    Excluded <b>{s.excluded}</b>
                  </button>
                )}
              </div>
              <IconButton label="Search line items" onClick={() => setSearching(true)}>
                <Search />
              </IconButton>
            </>
          )}
        </div>
      </div>
      <div className="table-wrap" ref={main} tabIndex={0} aria-label="Scrollable line items">
        <table className="review-table">
          <thead>
            <tr>
              <th scope="col" className="index">
                #
              </th>
              <th scope="col" className="item">
                Item
              </th>
              <th scope="col">Qty</th>
              <th scope="col" className="unit-price">
                Unit price
              </th>
              <th scope="col">Quoted</th>
              <th scope="col">Calculated</th>
              <th scope="col">Difference</th>
              <th scope="col" className="state">
                <span className="sr-only">Status</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {visible.map((r, i) => {
              const selected = active === r.index
              return (
                <tr
                  key={r.index}
                  ref={selected ? current : undefined}
                  data-line={r.index}
                  className={r.status + (selected ? ' selected' : '')}
                  tabIndex={0}
                  aria-selected={selected}
                  onClick={() => select(r.index)}
                  onKeyDown={(e) => key(e, i)}
                >
                  <td className="index">{r.index + 1}</td>
                  <td className="item">
                    <div title={r.values.item || 'Missing item'}>
                      {r.values.item || <em>Missing item</em>}
                      {review.edits[r.index] && <PencilLine className="edited-icon" aria-label="Reviewed" />}
                    </div>
                  </td>
                  <td>{r.parsed.qty ?? r.values.qty ?? '—'}</td>
                  <td className="unit-price">
                    {r.parsed.price !== null
                      ? amount(r.parsed.price, report, false, true, true)
                      : r.values.price || '—'}
                  </td>
                  <td>
                    {r.parsed.amount !== null
                      ? amount(r.parsed.amount, report, false, true)
                      : r.values.amount || '—'}
                  </td>
                  <td>{amount(r.expected, report, false, true)}</td>
                  <td className="gap">
                    {r.gap === null ? (
                      '—'
                    ) : Number(r.gap) === 0 ? (
                      <span className="muted">{amount(r.gap, report, false, true)}</span>
                    ) : (
                      amount(r.gap, report, true, true)
                    )}
                  </td>
                  <td className="state">
                    <StatusMark status={r.status} />
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
        {visible.length === 0 && (
          <div className="empty">
            <Search />
            No matching lines
            <button className="text-btn" onClick={reset}>
              Clear filters
            </button>
          </div>
        )}
      </div>
      {visible.includes(selected) ? (
        <LineDetail data={data} row={selected} edit={edit} next={next} />
      ) : (
        <div className="empty">
          <Info />
          Select a matching line to inspect it.
        </div>
      )}
    </section>
  )
}

export function ReviewFoot({ data }: { data: Bundle }) {
  const { summary: s, currency } = data.report
  const balanced = s.printed_gap !== null && !Number(s.printed_gap)
  return (
    <div className="review-foot">
      {s.subtotal !== null && (
        <span>
          {balanced ? <BadgeCheck /> : <Info />}Printed subtotal {amount(s.subtotal, data.report)}{' '}
          {balanced
            ? 'matches the included lines'
            : s.printed_gap !== null
              ? '· Difference ' + amount(s.printed_gap, data.report, true)
              : '· Unchecked'}
        </span>
      )}
      <span>Amounts in {currency} · Before tax · Half-up rounding</span>
    </div>
  )
}
