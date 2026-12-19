import { createRoot } from 'react-dom/client'
import { useEffect, useState } from 'react'
import {
  AlertCircle,
  ArrowLeft,
  ChevronDown,
  CircleHelp,
  Download,
  FileCheck2,
  FileSearch,
  ListChecks,
  GitCompareArrows,
  LoaderCircle,
  LockKeyhole,
  Settings2,
  Upload,
  X,
  ScanText,
} from 'lucide-react'
import '@fontsource-variable/dm-sans'
import './style.css'
import './dialogs.css'
import './responsive.css'
import { FileBadge, IconButton } from './Common'
import { EditDialog, ExportDialog, HelpDialog, ImportDialog, OptionsDialog, ProofDialog } from './Dialogs'
import { LinePanel, Metrics, ReviewFoot, SourcePanel, Warnings } from './ReviewPanel'
import { ComparePanel } from './Comparison'
import {
  check,
  compact,
  defaults,
  download,
  errorText,
  getConfig,
  plural,
  preferred,
  sample,
  upload,
  type Bundle,
  type Config,
  type Criteria,
  type Edit,
  type Format,
  type ImportOptions,
  type Review,
  type Side,
} from './domain'

type Dialog = 'import' | 'settings' | 'edit' | 'export' | 'help' | 'proof'
type Session = { original: Bundle; revision?: Bundle }
function App() {
  const [config, setConfig] = useState<Config>()
  const [session, setSession] = useState<Session>()
  const [side, setSide] = useState<Side>('original')
  const [view, setView] = useState<'review' | 'compare'>('review')
  const [active, setActive] = useState({ original: 0, revision: 0 })
  const [target, setTarget] = useState<Side>('original')
  const [dialog, setDialog] = useState<Dialog>()
  const [initial, setInitial] = useState<File>()
  const [busy, setBusy] = useState('Reading the sample quote…')
  const [error, setError] = useState('')
  const [epoch, setEpoch] = useState(0)
  const [mobile, setMobile] = useState('lines')
  const data = session?.[side]
  const focused = session?.[target]
  const dirty = session?.original.dirty || session?.revision?.dirty
  useEffect(() => {
    let current = true
    Promise.all([getConfig(), sample('materials.pdf')])
      .then(([settings, original]) => {
        if (!current) return
        setSession({ original })
        setConfig(settings)
        setActive({ original: preferred(original), revision: 0 })
      })
      .catch((e) => {
        if (current) setError(errorText(e))
      })
      .finally(() => {
        if (current) setBusy('')
      })
    return () => {
      current = false
    }
  }, [])
  useEffect(() => {
    if (!dirty) return
    const prevent = (e: BeforeUnloadEvent) => {
      e.preventDefault()
      e.returnValue = true
    }
    window.addEventListener('beforeunload', prevent)
    return () => window.removeEventListener('beforeunload', prevent)
  }, [dirty])
  useEffect(() => {
    function drag(e: DragEvent) {
      if (e.dataTransfer?.types.includes('Files')) e.preventDefault()
    }
    function drop(e: DragEvent) {
      if (!e.dataTransfer?.files.length) return
      e.preventDefault()
      if (!busy && !dialog) show('import', view === 'compare' ? 'revision' : side, e.dataTransfer.files[0])
    }
    window.addEventListener('dragover', drag)
    window.addEventListener('drop', drop)
    return () => {
      window.removeEventListener('dragover', drag)
      window.removeEventListener('drop', drop)
    }
  })
  function show(name: Dialog, destination = side, file?: File) {
    if (busy) return
    setError('')
    setInitial(file)
    setTarget(destination)
    setDialog(name)
  }
  function close() {
    setDialog(undefined)
    setError('')
    setInitial(undefined)
  }
  async function run(message: string, task: () => Promise<void>) {
    if (busy) return
    setBusy(message)
    setError('')
    try {
      await task()
      close()
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy('')
    }
  }
  if (!config || !session || !data)
    return (
      <div className="splash" role="status">
        <img width={48} height={48} src="./logo.svg" alt="" />
        <h1>QuoteRowCheck</h1>
        {error ? (
          <>
            <p role="alert">{error}</p>
            <button className="btn" onClick={() => location.reload()}>
              Try again
            </button>
          </>
        ) : (
          <p>
            <LoaderCircle className="spin" />
            {busy}
          </p>
        )}
      </div>
    )
  const { review, report } = data
  const { source } = review
  const index = active[side]
  const select = (i: number) => setActive((prev) => ({ ...prev, [side]: i }))
  function inspect(which: Side, idx?: number) {
    if (idx !== undefined) setActive((prev) => ({ ...prev, [which]: idx }))
    setSide(which)
    setView('review')
    setError('')
    setMobile('lines')
  }
  function replace(next: Bundle, which: Side) {
    setSession((prev) => ({ ...prev!, [which]: next }))
    setActive((prev) => ({ ...prev, [which]: preferred(next) }))
    setMobile('lines')
    setEpoch((v) => v + 1)
    if (view === 'review') setSide(which)
  }
  function attach(file: File) {
    run('Checking the original file…', async () => {
      if (file.size > 12 * 1024 * 1024) throw new Error('Choose the original file of 12 MiB or less.')
      const bytes = await file.arrayBuffer()
      const fingerprint = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)))
        .map((n) => n.toString(16).padStart(2, '0'))
        .join('')
      if (!source.fingerprint || fingerprint !== source.fingerprint)
        throw new Error(
          'The selected file differs from the saved source. Choose the original, unchanged file.',
        )
      const restored = await upload(file, {
        ...defaults,
        ocr: source.method === 'Local OCR' ? 'always' : 'auto',
      })
      setSession((prev) => ({
        ...prev!,
        [side]: { ...data!, restored: false, file, previews: restored.previews },
      }))
    })
  }
  function openFile(file: File, options: ImportOptions) {
    run('Reading the document on this computer…', async () => {
      replace(await upload(file, options), target)
    })
  }
  function openSample(name: string, which = target) {
    run(name.endsWith('.png') ? 'Running local OCR…' : 'Checking the sample…', async () => {
      replace(await sample(name), which)
    })
  }
  function update(next: Review) {
    run('Recalculating lines…', async () => {
      const report = await check(next)
      setSession((prev) => ({ ...prev!, [target]: { ...prev![target], review: next, report, dirty: true } }))
    })
  }
  async function crossCheck() {
    if (!data || busy) return
    setBusy('Reading the page images with local OCR…')
    setError('')
    try {
      const scan = data.sample
        ? await sample(data.sample, 'always')
        : await upload(data.file!, { ...defaults, ocr: 'always' })
      const next = { ...review, verification: scan.review.source }
      const checked = await check(next)
      const matched =
        checked.evidence?.rows.find((r) => r.status === 'different') ??
        checked.evidence?.rows.find((r) => r.status !== 'agree')
      setSession((prev) => ({ ...prev!, [side]: { ...data, review: next, report: checked, dirty: true } }))
      if (matched) select(matched.index)
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy('')
    }
  }
  function saveEdit(edit?: Edit) {
    const edits = { ...review.edits }
    if (edit) edits[index] = edit
    else delete edits[index]
    update({ ...review, edits })
  }
  function save(kind: Format) {
    run('Preparing the report…', async () => {
      await download('export/' + kind, review, compact(source.filename) + '-review.' + kind)
      if (kind === 'json') setSession((prev) => ({ ...prev!, [side]: { ...data, dirty: false } }))
    })
  }
  function changes(by: Criteria) {
    run('Preparing the comparison…', () =>
      download(
        'comparison.csv',
        { before: session!.original.review, after: session!.revision!.review, by },
        'quote-changes.csv',
      ),
    )
  }
  const dialogProps = { close, error, busy }
  return (
    <>
      <header className="app-header">
        <div className="container header-inner">
          <div className="brand">
            <img width="35" height="35" src="./logo.svg" alt="" />
            QuoteRowCheck
          </div>
          <nav aria-label="Workspace">
            <button aria-current={view === 'review' ? 'page' : undefined} onClick={() => inspect(side)}>
              <FileCheck2 />
              Review
            </button>
            <button
              aria-current={view === 'compare' ? 'page' : undefined}
              onClick={() => {
                setView('compare')
                setError('')
              }}
            >
              <GitCompareArrows />
              Compare
            </button>
          </nav>
          <div className="header-actions">
            <span className="privacy">
              <LockKeyhole />
              Local processing
            </span>
            <IconButton label="Help" onClick={() => show('help')}>
              <CircleHelp />
            </IconButton>
            <button
              className="btn primary"
              onClick={() => show('import', view === 'compare' ? 'revision' : side)}
            >
              <Upload />
              Import quote
            </button>
          </div>
        </div>
      </header>
      {error && !dialog && (
        <div role="alert" className="alert error container">
          <AlertCircle />
          {error}
          <IconButton label="Dismiss error" onClick={() => setError('')}>
            <X />
          </IconButton>
        </div>
      )}
      {busy && !dialog && (
        <div role="status" className="busy">
          <LoaderCircle className="spin" />
          {busy}
        </div>
      )}
      {view === 'review' ? (
        <main className="container workspace">
          {session.revision && (
            <div className="switcher">
              <button className="text-btn" onClick={() => setView('compare')}>
                <ArrowLeft />
                Back to comparison
              </button>
              <div className="filters">
                <button aria-pressed={side === 'original'} onClick={() => inspect('original')}>
                  Original
                </button>
                <button aria-pressed={side === 'revision'} onClick={() => inspect('revision')}>
                  Revision
                </button>
              </div>
            </div>
          )}
          <div className="titlebar">
            <div className="file-title">
              <FileBadge name={source.filename} />
              <div>
                <div className="title-row">
                  <h1 title={source.filename}>{source.filename}</h1>
                  {data.sample && (
                    <button className="sample-tag" onClick={() => show('import')}>
                      Sample
                      <ChevronDown />
                    </button>
                  )}
                  {data.dirty && (
                    <span className="unsaved" title="Export JSON to keep your edits">
                      Unsaved
                    </span>
                  )}
                </div>
                <div className="file-info">
                  <span>{source.method}</span>
                  <span>
                    {source.sheet ||
                      (data.previews.length
                        ? plural(source.pages, 'page')
                        : plural(source.rows.length, 'line'))}
                  </span>
                  <span>{report.currency}</span>
                </div>
              </div>
            </div>
            <div className="btn-row">
              {(report.evidence ||
                (!data.restored &&
                  source.kind === 'pdf' &&
                  !source.method.includes('OCR') &&
                  config.ocr)) && (
                <button
                  className="btn proof-btn"
                  title="Compare PDF text to the visible page"
                  onClick={() => show('proof')}
                >
                  <ScanText />
                  {report.evidence ? 'OCR results' : 'Cross-check'}
                </button>
              )}
              <button className="btn" onClick={() => show('settings')}>
                <Settings2 />
                Settings
              </button>
              <button className="btn export-btn" onClick={() => show('export')}>
                <Download />
                Export report
                <ChevronDown />
              </button>
            </div>
          </div>
          <Metrics report={report} />
          <Warnings data={data} attach={attach} configure={() => show('settings')} />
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
          <div className={'split show-' + mobile} key={side + '-' + epoch}>
            <SourcePanel data={data} active={index} select={select} />
            <LinePanel data={data} active={index} select={select} edit={() => show('edit')} />
          </div>
          <ReviewFoot data={data} />
        </main>
      ) : (
        <ComparePanel
          before={session.original}
          after={session.revision}
          choose={(s) => show('import', s)}
          open={inspect}
          configure={(s) => show('settings', s)}
          save={changes}
          demo={() =>
            openSample(
              session.original.sample === 'materials.pdf' ? 'revision.pdf' : 'revision.csv',
              'revision',
            )
          }
        />
      )}
      {dialog === 'import' && (
        <ImportDialog
          {...dialogProps}
          config={config}
          side={target}
          prior={focused}
          choose={openFile}
          load={(n) => openSample(n)}
          initial={initial}
        />
      )}
      {dialog === 'settings' && focused && (
        <OptionsDialog
          {...dialogProps}
          data={focused}
          config={config}
          apply={update}
          changeSheet={(name) => {
            if (focused.file) openFile(focused.file, { ...defaults, sheet: name })
          }}
        />
      )}
      {dialog === 'edit' && (
        <EditDialog {...dialogProps} data={data} row={report.rows[index]} save={saveEdit} />
      )}
      {dialog === 'export' && <ExportDialog {...dialogProps} data={data} save={save} />}
      {dialog === 'proof' && (
        <ProofDialog
          {...dialogProps}
          data={data}
          run={crossCheck}
          inspect={(i) => {
            select(i)
            close()
            setMobile('lines')
          }}
        />
      )}
      {dialog === 'help' && <HelpDialog {...dialogProps} config={config} />}
    </>
  )
}
createRoot(document.getElementById('root')!).render(<App />)
