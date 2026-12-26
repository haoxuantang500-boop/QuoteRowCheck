import { createRoot } from 'react-dom/client'
import { useEffect, useState } from 'react'
import {
  ArrowLeft,
  ArrowRight,
  Download,
  FileSearch,
  FileSpreadsheet,
  ListChecks,
  MonitorDown,
} from 'lucide-react'
import '@fontsource-variable/dm-sans'
import './style.css'
import './dialogs.css'
import './responsive.css'
import './demo.css'
import { Modal } from './Common'
import { ComparisonRow } from './Comparison'
import { LinePanel, SourcePanel } from './ReviewPanel'
import { amount, labels, type Bundle, type Comparison, type Side } from './domain'

type Example = Bundle & { fileUrl: string; workbook: string }
const project = 'https://github.com/haoxuantang500-boop/QuoteRowCheck'
const hosted = /^https?:$/.test(window.location.protocol)
const tabs = ['arithmetic', 'ocr', 'revision']
function currentCase() {
  return Math.max(0, tabs.indexOf(window.location.hash.slice(1)))
}

const cases = [
  [
    'Line arithmetic',
    'Two wrong lines, one balanced quote',
    'The supplier’s £1,486.10 subtotal adds up. Two lines miss by £25 in opposite directions. Select Next flag to inspect both pages.',
  ],
  [
    'PDF vs OCR',
    'The visible page says two. The PDF text says three.',
    'Both versions add up. Local OCR of the page image disagrees with the searchable text in this fictional scan. Select a line to see both readings.',
  ],
  [
    'Revision',
    'What changed when the price fell by £5?',
    'Two amounts were corrected, a unit changed and one product replaced another. Choose an amount to see its source.',
  ],
]
const data = JSON.parse(document.getElementById('demo-data')!.textContent!) as {
  materials: Example
  revision: Example
  layers: Example
  comparison: Comparison
  logo: string
}
function Guide({ close }: { close: () => void }) {
  return (
    <Modal
      title="Run the full app"
      subtitle="This tour uses precomputed sample results."
      close={close}
      busy=""
      error=""
    >
      <div className="guide-list">
        <section>
          <h3>1. Open the project folder</h3>
          <p>
            {hosted ? (
              <a href={project + '/releases/latest'} className="source-link" target="_blank" rel="noreferrer">
                Download the source release on GitHub
              </a>
            ) : (
              'Download the source release of QuoteRowCheck'
            )}{' '}
            and extract it. The full app includes the Python engine, bundled web interface and setup guide.
          </p>
        </section>
        <section>
          <h3>2. Launch on your computer</h3>
          <p>
            Install Python 3.12 or uv. On macOS open Start.command, or open Start.cmd on Windows. For Linux,
            run <code>sh Start.command</code> from the project root.
          </p>
        </section>
        <section>
          <h3>3. Import a quote</h3>
          <p>
            After the initial dependency download, import a PDF, CSV, TSV, Excel sheet or image locally. Check
            the source before making edits. Export JSON to resume your review.
          </p>
        </section>
      </div>
      <p className="hint">
        {hosted
          ? 'This demo only uses bundled samples. Your own documents stay in the local app.'
          : 'The standalone demo works offline.'}{' '}
        Sample documents are fictional and contain deliberate errors.
      </p>
      <div className="modal-actions">
        <button className="btn primary" onClick={close}>
          Back to samples
        </button>
      </div>
    </Modal>
  )
}
function Demo() {
  const [topic, setTopic] = useState(currentCase)
  const [line, select] = useState(1)
  const [side, setSide] = useState<Side>()
  const [mobile, setMobile] = useState('lines')
  const [help, setHelp] = useState(false)
  const [showAll, setShowAll] = useState(false)
  const quote = topic === 1 ? data.layers : side === 'revision' ? data.revision : data.materials
  const rows = quote.report.rows
  const evidence = quote.report.evidence?.rows[line]
  const summary = quote.report.summary
  const diff = data.comparison
  const comparing = topic === 2 && !side
  useEffect(() => {
    const change = () => resetCase(currentCase())
    window.addEventListener('hashchange', change)
    return () => window.removeEventListener('hashchange', change)
  }, [])
  function choose(i: number) {
    if (hosted) window.history.replaceState(null, '', '#' + tabs[i])
    resetCase(i)
  }
  function resetCase(i: number) {
    setSide(undefined)
    setTopic(i)
    select(1)
    setMobile('lines')
    setShowAll(false)
  }
  function open(doc: Side, n = 0) {
    setSide(doc)
    select(n)
    setMobile('source')
  }
  return (
    <>
      <header className="app-header">
        <div className="container header-inner">
          <a
            className="brand"
            href={hosted ? '../' : '#arithmetic'}
            aria-label={hosted ? 'QuoteRowCheck home' : 'QuoteRowCheck'}
          >
            <img width="35" height="35" src={data.logo} alt="" />
            QuoteRowCheck
          </a>
          <span className="demo-chip">Interactive demo</span>
          {hosted && (
            <a className="project-link" href={project} target="_blank" rel="noreferrer">
              GitHub <ArrowRight />
            </a>
          )}
          <button className="btn primary" onClick={() => setHelp(true)}>
            <MonitorDown />
            Run locally
          </button>
        </div>
      </header>
      <main className="container">
        <nav className="tour-nav" aria-label="Cases">
          {cases.map(([label], i) => (
            <button key={i} onClick={() => choose(i)} aria-current={topic === i ? 'page' : undefined}>
              <span>{i + 1}</span>
              {label}
            </button>
          ))}
        </nav>
        <section className="demo-heading">
          <div>
            <h1>{cases[topic][1]}</h1>
            <p>{cases[topic][2]}</p>
          </div>
          {!comparing && (
            <div className="btn-row">
              <a className="btn" href={quote.fileUrl} download={quote.review.source.filename}>
                <Download />
                Sample PDF
              </a>
              <a
                className="btn"
                href={quote.workbook}
                download={quote.review.source.filename.replace('.pdf', '-review.xlsx')}
              >
                <FileSpreadsheet />
                Excel report
              </a>
            </div>
          )}
        </section>
        {comparing ? (
          <section className="panel changes demo-changes">
            <div className="change-header">
              <div>
                <h2>
                  Original £1,486.10 <ArrowRight /> Revision £1,481.10
                </h2>
                <span>
                  Matched by item code · {diff.counts.changed} changed · {diff.counts.added} added ·{' '}
                  {diff.counts.removed} removed
                </span>
              </div>
              <button className="btn" onClick={() => setShowAll(!showAll)}>
                {showAll ? 'Show differences' : 'Show all items'}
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
                  {diff.rows
                    .filter((r) => showAll || r.match !== 'unchanged')
                    .map((pair) => (
                      <ComparisonRow
                        key={pair.key}
                        before={data.materials}
                        after={data.revision}
                        pair={pair}
                        open={open}
                      />
                    ))}
                </tbody>
              </table>
            </div>
          </section>
        ) : (
          <>
            {topic === 2 && (
              <button className="text-btn back" onClick={() => choose(2)}>
                <ArrowLeft />
                Back to changes
              </button>
            )}
            <div className={'case-summary panel case-' + topic}>
              {topic === 1 && evidence ? (
                <>
                  <div>
                    <small>Source line {line + 1}</small>
                    <b>{rows[line].values.item}</b>
                  </div>
                  <div>
                    <small>PDF text · Qty / Amount</small>
                    <b>
                      {rows[line].values.qty} / £{rows[line].values.amount}
                    </b>
                  </div>
                  <div>
                    <small>Page OCR · Qty / Amount</small>
                    <b>
                      {evidence.values.qty} / £{evidence.values.amount}
                    </b>
                  </div>
                  <div>
                    <small>Fields that differ</small>
                    <b className={evidence.changed.length ? 'accent' : ''}>
                      {evidence.changed.map((k) => labels[k]).join(', ') || 'None'}
                    </b>
                  </div>
                </>
              ) : (
                <>
                  <div>
                    <small>{quote.review.source.filename}</small>
                    <b>{summary.checked} lines</b>
                  </div>
                  <div>
                    <small>Quoted / calculated</small>
                    <b>
                      {amount(summary.quoted, quote.report)} / {amount(summary.calculated, quote.report)}
                    </b>
                  </div>
                  <div>
                    <small>Net difference</small>
                    <b>{amount(summary.difference, quote.report, true)}</b>
                  </div>
                  <div>
                    <small>Arithmetic check</small>
                    <b className={summary.mismatches ? 'accent' : ''}>{summary.mismatches} mismatches</b>
                  </div>
                </>
              )}
            </div>
            <div className="filters mobile-tabs">
              <button aria-pressed={mobile === 'lines'} onClick={() => setMobile('lines')}>
                <ListChecks />
                Line items
              </button>
              <button aria-pressed={mobile === 'source'} onClick={() => setMobile('source')}>
                <FileSearch />
                View source
              </button>
            </div>
            <div className={'split show-' + mobile} key={quote.review.source.filename}>
              <SourcePanel data={quote} active={line} select={select} />
              <LinePanel data={quote} active={line} select={select} />
            </div>
          </>
        )}
        <footer className="tour-footer">
          <span>Read-only demo · Fictional supplier data{!hosted && ' · All files included'}</span>
          {hosted && (
            <a
              className="source-link"
              href={
                project +
                '/issues/new?template=demo-feedback.yml&example=' +
                encodeURIComponent(cases[topic][0])
              }
              target="_blank"
              rel="noreferrer"
            >
              Give feedback on GitHub
            </a>
          )}
          <button className="text-btn" onClick={() => choose((topic + 1) % 3)}>
            {topic === 2 ? 'Start again' : 'Next case'} <ArrowRight />
          </button>
        </footer>
      </main>
      {help && <Guide close={() => setHelp(false)} />}
    </>
  )
}
createRoot(document.getElementById('root')!).render(<Demo />)
