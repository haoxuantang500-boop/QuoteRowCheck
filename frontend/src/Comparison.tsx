import { useEffect, useState } from 'react'
import {
  AlertTriangle,
  ArrowRight,
  ArrowUpRight,
  Columns2,
  Download,
  FilePlus2,
  GitCompareArrows,
  LoaderCircle,
  RefreshCw,
  Settings2,
  Upload,
} from 'lucide-react'
import { FileBadge } from './Common'
import {
  amount,
  compare,
  errorText,
  labels,
  plural,
  refText,
  type Bundle,
  type Comparison,
  type Criteria,
  type Field,
  type Line,
  type Match,
  type Pair,
  type Side,
} from './domain'

type Props = {
  before: Bundle
  after?: Bundle
  choose: (side: Side) => void
  open: (side: Side, index?: number) => void
  configure: (side: Side) => void
  save: (by: Criteria) => void
  demo: () => void
}
function DocumentCard({ side, data, choose, open, configure }: Props & { side: Side; data?: Bundle }) {
  const meta = data?.review.source
  return (
    <section className="compare-document panel">
      <div className="subheading">
        <h3>{side === 'original' ? 'Original quote' : 'Revised quote'}</h3>
        {data && (
          <button className="text-btn" onClick={() => choose(side)}>
            <RefreshCw />
            Replace
          </button>
        )}
      </div>
      {data && meta ? (
        <>
          <div className="document-info">
            <FileBadge name={meta.filename} />
            <div>
              <b title={meta.filename}>{meta.filename}</b>
              <span>
                {plural(data.report.summary.checked, 'line')} · {data.report.currency} · {meta.method}
              </span>
            </div>
            <strong>{amount(data.report.summary.quoted, data.report)}</strong>
          </div>
          <div className="document-actions">
            <button className="text-btn" onClick={() => configure(side)}>
              <Settings2 />
              Settings
            </button>
            <button className="text-btn" onClick={() => open(side)}>
              {data.report.needs_review && <AlertTriangle className="warning-icon" />}Inspect quote{' '}
              <ArrowUpRight />
            </button>
          </div>
        </>
      ) : (
        <button className="upload-revision" onClick={() => choose(side)}>
          <FilePlus2 />
          Choose a quote to compare
        </button>
      )}
    </section>
  )
}

const states: Record<Match, string> = {
  ambiguous: 'Ambiguous',
  added: 'Added',
  removed: 'Removed',
  changed: 'Changed',
  unchanged: 'Unchanged',
}
const ordered: Match[] = ['changed', 'added', 'removed', 'ambiguous', 'unchanged']
function value(r: Line | undefined, f: Field | 'calculation', data: Bundle) {
  if (!r) return '—'
  if (f === 'calculation') return amount(r.expected, data.report)
  if (f === 'currency') return data.report.currency
  if (f === 'discount' && r.applied_discount)
    return r.applied_discount.endsWith('%')
      ? r.applied_discount
      : amount(r.applied_discount, data.report, false, false, true)
  if (f === 'amount') return amount(r.parsed.amount, data.report)
  if (f === 'price') return amount(r.parsed.price, data.report, false, false, true)
  return r.values[f] || '—'
}
export function ComparisonRow({
  pair,
  before,
  after,
  open,
}: {
  pair: Pair
  before: Bundle
  after: Bundle
  open: Props['open']
}) {
  const old = pair.before.map((i) => before.report.rows[i])
  const updated = pair.after.map((i) => after.report.rows[i])
  const a = old[0],
    b = updated[0]
  const one = b || a
  function cell(group: Line[], side: Side, data: Bundle) {
    return group.length ? (
      group.map((r) => (
        <button
          key={r.index}
          className="version-cell"
          onClick={() => open(side, r.index)}
          title={'Open ' + refText(r, data.review.source)}
        >
          <b>
            {amount(r.parsed.amount, data.report)}
            {r.status !== 'match' && <AlertTriangle className="warning-icon" aria-label="Review this line" />}
          </b>
          <span>
            {refText(r, data.review.source)}
            <ArrowUpRight />
          </span>
        </button>
      ))
    ) : (
      <span className="muted">—</span>
    )
  }
  return (
    <tr>
      <td>
        <span className={'tag ' + pair.match}>{states[pair.match]}</span>
      </td>
      <td>
        <b>{one.values.item || 'Missing item'}</b>
        <small>{one.values.sku}</small>
      </td>
      <td>
        {pair.match === 'ambiguous' ? (
          <span>Missing or duplicate key. Check all references.</span>
        ) : !pair.changed.length ? (
          <span className="muted">
            {pair.match === 'added'
              ? 'New in revision'
              : pair.match === 'removed'
                ? 'Absent from revision'
                : 'No field changes'}
          </span>
        ) : (
          pair.changed.map((k) => (
            <div className="change-values" key={k}>
              <small>{k === 'calculation' ? 'Calculated' : labels[k]}</small>
              <span>
                {value(a, k, before)} <ArrowRight /> {value(b, k, after)}
              </span>
            </div>
          ))
        )}
      </td>
      <td>{cell(old, 'original', before)}</td>
      <td>{cell(updated, 'revision', after)}</td>
      <td className="delta-col">{amount(pair.delta, after.report, true)}</td>
    </tr>
  )
}
export function ComparePanel(props: Props) {
  const { before, after, choose, open, save, demo } = props
  const [by, setBy] = useState<Criteria>('auto')
  const [diff, setDiff] = useState<Comparison>()
  const [message, setMessage] = useState('')
  const [filter, setFilter] = useState<Match | 'differences' | 'all'>('differences')
  const hasCodes = before.review.mapping.sku !== undefined && after?.review.mapping.sku !== undefined
  const criteria = by === 'sku' && !hasCodes ? 'auto' : by
  useEffect(() => {
    let active = true
    setDiff(undefined)
    setMessage('')
    setFilter('differences')
    if (after)
      compare(before.review, after.review, criteria)
        .then((result) => {
          if (active) {
            setDiff(result)
            if (result.counts.unchanged === result.rows.length) setFilter('all')
          }
        })
        .catch((err) => {
          if (active) setMessage(errorText(err))
        })
    return () => {
      active = false
    }
  }, [before.review, after?.review, criteria])
  const sample = before.sample
  const canDemo =
    sample === 'materials.pdf' || sample === 'quote.csv' || sample === 'quote.pdf' || sample === 'scan.png'
  const filtered = diff?.rows
    .filter(
      (p) => filter === 'all' || (filter === 'differences' ? p.match !== 'unchanged' : p.match === filter),
    )
    .sort((a, b) => ordered.indexOf(a.match) - ordered.indexOf(b.match))
  return (
    <main className="container compare-view">
      <div className="titlebar">
        <div>
          <h1>Compare quotes</h1>
          <p>See what changed between two versions of a supplier quote.</p>
        </div>
        {diff && (
          <button className="btn primary" onClick={() => save(criteria)}>
            <Download />
            Export changes
          </button>
        )}
      </div>
      <div className="compare-docs">
        <DocumentCard side="original" data={before} {...props} />
        <DocumentCard side="revision" data={after} {...props} />
      </div>
      {!after && (
        <section className="panel compare-empty">
          <span className="drop-icon">
            <GitCompareArrows />
          </span>
          <h2>Check a revision line by line</h2>
          <p>
            Match item codes or names to find price, quantity and unit changes, even when the lines move.
            Duplicate matches are set aside for review.
          </p>
          <div className="btn-row">
            {canDemo && (
              <button className="btn" onClick={demo}>
                <Columns2 />
                Try sample revision
              </button>
            )}
            <button className="btn primary" onClick={() => choose('revision')}>
              <Upload />
              Import revision
            </button>
          </div>
        </section>
      )}
      {message && (
        <div className="alerts" role="alert">
          <div>
            <AlertTriangle />
            {message}
          </div>
        </div>
      )}
      {after && (
        <section className="panel changes">
          <div className="change-header">
            <div>
              <h2>Line changes</h2>
              {diff && (
                <span>
                  Matched by {labels[diff.by].toLowerCase()} · Change in quoted total{' '}
                  <strong>
                    {diff.total_change === null ? 'withheld' : amount(diff.total_change, before.report, true)}
                  </strong>
                </span>
              )}
            </div>
            <label>
              Match by
              <select value={criteria} onChange={(e) => setBy(e.target.value as Criteria)}>
                <option value="auto">Automatic</option>
                <option value="sku" disabled={!hasCodes}>
                  Item code
                </option>
                <option value="item">Item name</option>
              </select>
            </label>
          </div>
          {diff && (
            <>
              {!diff.same_currency && (
                <div className="alerts">
                  <div>
                    <AlertTriangle />
                    The currencies differ. Monetary changes are withheld.
                  </div>
                </div>
              )}
              {(before.report.needs_review || after.report.needs_review) && (
                <div className="alerts">
                  <div>
                    <AlertTriangle />
                    At least one quote has flags or warnings. Inspect the sources before using the comparison.
                  </div>
                </div>
              )}
              <div className="filters change-filters">
                <button aria-pressed={filter === 'differences'} onClick={() => setFilter('differences')}>
                  Differences <b>{diff.rows.length - diff.counts.unchanged}</b>
                </button>
                {ordered.map((state) => (
                  <button
                    key={state}
                    aria-pressed={filter === state}
                    disabled={!diff.counts[state]}
                    onClick={() => setFilter(state)}
                  >
                    {states[state]} <b>{diff.counts[state]}</b>
                  </button>
                ))}
                <button aria-pressed={filter === 'all'} onClick={() => setFilter('all')}>
                  All <b>{diff.rows.length}</b>
                </button>
              </div>
              <div className="change-table-wrap">
                <table className="diff-table">
                  <thead>
                    <tr>
                      <th>Status</th>
                      <th>Item</th>
                      <th>Field changes</th>
                      <th>Original</th>
                      <th>Revision</th>
                      <th className="delta-col">Amount change</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filtered?.map((p) => (
                      <ComparisonRow key={p.key} before={before} after={after} pair={p} open={open} />
                    ))}
                  </tbody>
                </table>
              </div>
              {!filtered?.length && <div className="empty">No lines in this group.</div>}
            </>
          )}
          {!diff && !message && (
            <div className="empty">
              <LoaderCircle className="spin" />
              Matching lines…
            </div>
          )}
        </section>
      )}
    </main>
  )
}
