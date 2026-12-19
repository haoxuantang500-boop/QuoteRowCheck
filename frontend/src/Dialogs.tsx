import { useRef, useState } from 'react'
import {
  AlertTriangle,
  ArrowRight,
  Check,
  ChevronRight,
  CloudOff,
  Download,
  FileCode2,
  FileSpreadsheet,
  FolderOpen,
  Info,
  RotateCcw,
  ShieldCheck,
  ScanText,
  Table2,
  Upload,
} from 'lucide-react'
import {
  amount,
  defaults,
  extensionList,
  fields,
  labels,
  plural,
  refText,
  required,
  type Bundle,
  type Config,
  type Edit,
  type Field,
  type Format,
  type ImportOptions,
  type Line,
  type Mapping,
  type Mode,
  type Review,
  type Settings,
  type Side,
  type Values,
} from './domain'
import { FileBadge, Modal, StatusMark, type DialogProps } from './Common'

export function ImportDialog({
  config,
  side,
  prior,
  choose,
  load,
  initial,
  ...props
}: DialogProps & {
  config: Config
  side: Side
  prior?: Bundle
  initial?: File
  choose: (file: File, options: ImportOptions) => void
  load: (name: string) => void
}) {
  const [file, setFile] = useState<File | undefined>(initial)
  const [drag, setDrag] = useState(false)
  const [opts, setOpts] = useState(defaults)
  const picker = useRef<HTMLInputElement>(null)
  const isTable = !!file && /\.(tsv|csv|xlsx)$/i.test(file.name)
  const isExcel = !!file && /\.xlsx$/i.test(file.name)
  const isJSON = !!file && /\.json$/i.test(file.name)
  const samples = Object.entries(config.samples).filter(
    ([name]) => config.ocr || !['scan.png', 'layers.pdf'].includes(name),
  )
  if (side === 'revision')
    samples.sort(([a], [b]) => Number(b.startsWith('revision')) - Number(a.startsWith('revision')))
  function select(f?: File) {
    if (f) {
      setFile(f)
      setOpts(defaults)
    }
  }
  return (
    <Modal
      {...props}
      title={side === 'revision' ? 'Import revised quote' : 'Import quote'}
      subtitle="Open a supplier document or resume a saved review."
    >
      {prior?.dirty && (
        <div className="alert">
          <AlertTriangle />
          Importing a new file will replace unsaved decisions for {prior.review.source.filename}. Export a
          JSON report first to keep them.
        </div>
      )}
      <form
        onSubmit={(e) => {
          e.preventDefault()
          if (file) choose(file, opts)
        }}
      >
        <input
          ref={picker}
          hidden
          type="file"
          data-testid="quote-file"
          accept={extensionList}
          onChange={(e) => {
            select(e.target.files?.[0])
            e.target.value = ''
          }}
        />
        <button
          type="button"
          className={'drop-zone ' + (drag ? 'drag' : '')}
          onClick={() => picker.current?.click()}
          onDragOver={(e) => {
            e.preventDefault()
            setDrag(true)
          }}
          onDragLeave={() => setDrag(false)}
          onDrop={(e) => {
            e.preventDefault()
            e.stopPropagation()
            setDrag(false)
            select(e.dataTransfer.files[0])
          }}
        >
          {file ? (
            <FileBadge name={file.name} />
          ) : (
            <span className="drop-icon">
              <Upload />
            </span>
          )}
          <b>{file?.name || 'Drop a quote here or choose a file'}</b>
          <span>
            {file
              ? Math.ceil(file.size / 1024).toLocaleString('en-US') + ' KB · Choose another file'
              : 'PDF, XLSX, CSV, TSV' + (config.ocr ? ', JPG, PNG' : '') + ' or saved JSON'}
          </span>
        </button>
        <div className="file-limit">
          Up to {config.max_bytes / 1048576} MiB · {config.max_pages} PDF pages ·{' '}
          {plural(config.max_rows, 'line')} · English headers
        </div>
        {isTable && (
          <div className="two-cols import-options">
            <label>
              Header row
              <input
                type="number"
                min="1"
                max="200000"
                placeholder="Detect automatically"
                value={opts.header_row === '0' ? '' : opts.header_row}
                onChange={(e) => setOpts({ ...opts, header_row: e.target.value || '0' })}
              />
            </label>
            {isExcel && (
              <label>
                Worksheet name
                <input
                  placeholder="Detect a quote sheet"
                  value={opts.sheet}
                  maxLength={128}
                  onChange={(e) => setOpts({ ...opts, sheet: e.target.value })}
                />
              </label>
            )}
          </div>
        )}
        {file && !isTable && !isJSON && config.ocr && (
          <label className="import-options">
            Text extraction
            <select
              aria-label="Text extraction"
              value={opts.ocr}
              onChange={(e) => setOpts({ ...opts, ocr: e.target.value as Mode })}
            >
              <option value="auto">Automatic · OCR for scans</option>
              <option value="always">Always use local OCR</option>
              <option value="never">PDF text only</option>
            </select>
          </label>
        )}
        {isJSON && (
          <p className="hint">
            Saved JSON includes the extracted table and your decisions. Page images are omitted.
          </p>
        )}
        {!config.ocr && !isTable && !isJSON && (
          <p className="hint">
            This installation can read text PDFs. Install the OCR extra to read scans and photos.
          </p>
        )}
        {file && (
          <button className="btn primary full-width" type="submit">
            <FolderOpen />
            {isJSON ? 'Resume review' : 'Open and check'}
          </button>
        )}
      </form>
      {!file && (
        <>
          <div className="section-label">Try a sample</div>
          <div className="sample-list">
            {samples.map(([name, title]) => (
              <div key={name}>
                <button className="sample" onClick={() => load(name)}>
                  <FileBadge name={name} />
                  <span>
                    <b>{title}</b>
                    <small>{name}</small>
                  </span>
                </button>
                <a
                  className="icon-button"
                  href={'/api/samples/' + name}
                  download
                  aria-label={'Download ' + name}
                  title={'Download ' + name}
                >
                  <Download />
                </a>
              </div>
            ))}
          </div>
        </>
      )}
      <div className="privacy-line">
        <CloudOff /> Files are processed on this computer.
      </div>
    </Modal>
  )
}

export function OptionsDialog({
  data,
  config,
  apply,
  changeSheet,
  ...props
}: DialogProps & {
  data: Bundle
  config: Config
  apply: (review: Review) => void
  changeSheet: (sheet: string) => void
}) {
  const { review, report } = data
  const { source } = review
  const [map, setMap] = useState<Mapping>(review.mapping)
  const [opts, setOpts] = useState<Settings>(review.settings)
  const [sheet, setSheet] = useState(source.sheet)
  const duplicate = Object.values(map).length !== new Set(Object.values(map)).size
  const missing = required.filter((f) => map[f] === undefined)
  const remap = fields.some((f) => map[f] !== review.mapping[f])
  const switching = sheet !== source.sheet
  const reset = Object.keys(review.edits).length > 0 && (remap || switching)
  const [consent, setConsent] = useState(false)
  function assign(f: Field, v: string) {
    const mapping = { ...map }
    if (v === '') delete mapping[f]
    else mapping[f] = Number(v)
    setMap(mapping)
  }
  return (
    <Modal
      {...props}
      title="Review settings"
      subtitle={source.filename + ' · ' + plural(source.rows.length, 'line')}
      wide
    >
      <form
        onSubmit={(e) => {
          e.preventDefault()
          if (switching) changeSheet(sheet)
          else apply({ ...review, mapping: map, settings: opts, edits: reset ? {} : review.edits })
        }}
      >
        {source.sheets.length > 1 && data.file && !data.restored && (
          <label className="sheet-select">
            Worksheet
            <select aria-label="Worksheet" value={sheet} onChange={(e) => setSheet(e.target.value)}>
              {source.sheets.map((s) => (
                <option key={s}>{s}</option>
              ))}
            </select>
          </label>
        )}
        {!switching ? (
          <>
            <div className="two-cols">
              <label>
                Currency
                <select
                  aria-label="Currency"
                  value={opts.currency}
                  onChange={(e) => setOpts({ ...opts, currency: e.target.value })}
                >
                  <option value="AUTO">Automatic · {report.currency}</option>
                  {config.currencies.map((c) => (
                    <option key={c}>{c}</option>
                  ))}
                </select>
              </label>
              <label>
                Number format
                <select
                  aria-label="Number format"
                  value={opts.number_style}
                  onChange={(e) =>
                    setOpts({ ...opts, number_style: e.target.value as Settings['number_style'] })
                  }
                >
                  <option value="auto">Detect from values</option>
                  <option value="dot">1,234.56 · Decimal point</option>
                  <option value="comma">1.234,56 · Decimal comma</option>
                </select>
              </label>
            </div>
            <div className="subheading">
              <h3>Column mapping</h3>
              <span>* Required</span>
            </div>
            <div className="two-cols map-fields">
              {fields.map((f) => (
                <label key={f}>
                  {labels[f]}
                  {required.includes(f) ? ' *' : ''}
                  <select
                    aria-label={'Map ' + labels[f]}
                    value={map[f] ?? ''}
                    onChange={(e) => assign(f, e.target.value)}
                  >
                    <option value="">Unmapped</option>
                    {source.headers.map((h, i) => (
                      <option value={i} key={i}>
                        {i + 1}. {h || 'Untitled'} · {(source.rows[0].cells[i] || '—').slice(0, 42)}
                      </option>
                    ))}
                  </select>
                </label>
              ))}
            </div>
            <p className="hint">
              Choose the line amount before tax. A discount is a fixed amount unless the column or value
              indicates a percentage.
            </p>
            {duplicate && (
              <div className="alert">
                <AlertTriangle />
                Assign each column only once.
              </div>
            )}
            {!!missing.length && (
              <div className="alert">
                <AlertTriangle />
                Select a column for {missing.map((k) => labels[k]).join(', ')}.
              </div>
            )}
          </>
        ) : (
          <p className="hint">Opening this sheet will import a fresh table and detect the columns again.</p>
        )}
        {reset && (
          <label className="check-label">
            <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
            Clear existing edits and notes when changing columns or sheets.
          </label>
        )}
        <div className="modal-actions">
          <button type="button" className="btn" onClick={props.close}>
            Cancel
          </button>
          <button
            type="submit"
            className="btn primary"
            disabled={(!switching && (!!missing.length || duplicate)) || (reset && !consent)}
          >
            <Check />
            {switching ? 'Open worksheet' : 'Apply settings'}
          </button>
        </div>
      </form>
    </Modal>
  )
}

export function EditDialog({
  data,
  row,
  save,
  ...props
}: DialogProps & { data: Bundle; row: Line; save: (edit?: Edit) => void }) {
  const proof = data.report.evidence?.rows[row.index]
  const edit = data.review.edits[row.index]
  const [values, setValues] = useState<Values>(row.values)
  const [note, setNote] = useState(edit?.note ?? '')
  const [verified, setVerified] = useState(edit?.verified ?? false)
  const [excluded, setExcluded] = useState(edit?.excluded ?? false)
  function submit() {
    const overrides: Values = {}
    for (const field of fields)
      if ((values[field] || '') !== (row.original[field] || '')) overrides[field] = values[field] || ''
    save(
      Object.keys(overrides).length || note.trim() || excluded || verified
        ? { values: overrides, note: note.trim(), excluded, verified }
        : undefined,
    )
  }
  return (
    <Modal
      {...props}
      title={'Review line ' + (row.index + 1)}
      subtitle={data.review.source.filename + ' · ' + refText(row, data.review.source)}
      wide
    >
      <div className="edit-top">
        <b>Last check</b>
        <StatusMark status={row.status} full />
        <span>
          Calculated <strong>{amount(row.expected, data.report)}</strong>
        </span>
        <span>
          Difference <strong>{amount(row.gap, data.report, true)}</strong>
        </span>
      </div>
      {row.issues.length > 0 && <p className="hint">{row.issues.join(' ')}</p>}
      <form
        onSubmit={(e) => {
          e.preventDefault()
          submit()
        }}
      >
        {!!proof?.changed.length && (
          <div className="proof-edits">
            <b>OCR readings</b>
            <p>Compare these fields with the page before copying a value.</p>
            {proof.changed
              .filter((k) => data.review.mapping[k] !== undefined)
              .map((key) => (
                <div key={key}>
                  <span>
                    {labels[key]} <b>{proof.values[key] || 'Unreadable'}</b>
                  </span>
                  <button
                    className="text-btn"
                    type="button"
                    disabled={!proof.values[key] || values[key] === proof.values[key]}
                    onClick={() => setValues({ ...values, [key]: proof.values[key] })}
                  >
                    {values[key] === proof.values[key] && values[key]
                      ? 'Copied'
                      : 'Copy ' + labels[key].toLowerCase()}
                  </button>
                </div>
              ))}
          </div>
        )}
        <div className="two-cols map-fields edit-fields">
          {(['item', 'sku', 'qty', 'unit', 'price', 'amount', 'discount', 'currency'] as Field[])
            .filter((k) => data.review.mapping[k] !== undefined)
            .map((k) => (
              <label key={k}>
                {labels[k]}
                <input
                  type="text"
                  aria-label={labels[k]}
                  maxLength={1500}
                  value={values[k] ?? ''}
                  onChange={(e) => setValues({ ...values, [k]: e.target.value })}
                />
                {(values[k] ?? '') !== (row.original[k] ?? '') && (
                  <small>
                    Extracted <b>{row.original[k] || 'empty'}</b>
                  </small>
                )}
              </label>
            ))}
        </div>
        <label>
          Review note {excluded ? '*' : ''}
          <textarea
            aria-label="Review note"
            value={note}
            maxLength={500}
            rows={2}
            required={excluded}
            placeholder={
              excluded
                ? 'Explain why this line is excluded'
                : 'Record the reason for a change or a question for the supplier'
            }
            onChange={(e) => setNote(e.target.value)}
          />
        </label>
        <label className="check-label">
          <input type="checkbox" checked={verified} onChange={(e) => setVerified(e.target.checked)} />I
          checked the extraction against the source.
        </label>
        <label className="check-label">
          <input type="checkbox" checked={excluded} onChange={(e) => setExcluded(e.target.checked)} />
          Exclude this line from totals and comparisons.
        </label>
        <div className="hint note-info">
          <Info />
          Verification clears extraction flags only. The original values stay in the report.
        </div>
        <div className="modal-actions">
          {edit && (
            <button type="button" className="btn ghost push" onClick={() => save()}>
              <RotateCcw />
              Reset line
            </button>
          )}
          <button type="button" className="btn" onClick={props.close}>
            Cancel
          </button>
          <button className="btn primary" type="submit" disabled={excluded && !note.trim()}>
            Save review
          </button>
        </div>
      </form>
    </Modal>
  )
}

export function ExportDialog({
  data,
  save,
  ...props
}: DialogProps & { data: Bundle; save: (kind: Format) => void }) {
  return (
    <Modal
      {...props}
      title="Export report"
      subtitle={data.review.source.filename + ' · ' + plural(data.report.rows.length, 'line')}
    >
      <div className="download-list">
        {(
          [
            [
              'xlsx',
              'Excel workbook',
              'Line review, checks, extracted source and decisions.',
              FileSpreadsheet,
            ],
            ['csv', 'CSV table', 'Every line with reviewed and original fields.', Table2],
            [
              'json',
              'Saved review',
              'Reopen your work later. Includes extracted values and notes without page images.',
              FileCode2,
            ],
          ] as const
        ).map(([key, title, note, Icon]) => (
          <button key={key} className="download" onClick={() => save(key)}>
            <span className="drop-icon">
              <Icon />
            </span>
            <span>
              <b>
                {title} <small>.{key}</small>
              </b>
              <span>{note}</span>
            </span>
            <ChevronRight />
          </button>
        ))}
      </div>
      <p className="hint note-info">
        <ShieldCheck />
        Review reports can contain sensitive supplier information. Keep the original quote with your export.
      </p>
    </Modal>
  )
}

export function HelpDialog({ config, ...props }: DialogProps & { config: Config }) {
  return (
    <Modal
      {...props}
      title="How to review a quote"
      subtitle={'QuoteRowCheck ' + config.version + ' · Local processing'}
    >
      <div className="guide-list">
        <section>
          <h3>1. Confirm the source</h3>
          <p>
            Compare the table to every page. Check the column mapping, number format and currency in Settings.
            Scans can lose rows or words even when the amounts match.
          </p>
        </section>
        <section>
          <h3>2. Work through the flags</h3>
          <p>
            Choose a line to locate the evidence. On a text PDF, Cross-check reads the visible page with local
            OCR. Difference is the quoted amount minus quantity × unit price after a line discount. Each
            result is rounded half up. Opposite differences can cancel out in the total.
          </p>
        </section>
        <section>
          <h3>3. Separate corrections from questions</h3>
          <p>
            Correct misread text in Edit line. If the supplier printed the wrong amount, keep it and add a
            note. Confirm any correction with the supplier.
          </p>
        </section>
        <section>
          <h3>4. Compare &amp; save</h3>
          <p>
            Compare uses exact item codes or normalized names. Duplicate keys need manual matching. Export
            JSON before closing the tab to resume a review later. Page images are excluded.
          </p>
        </section>
      </div>
      <div className="alert">
        <Info />
        Checks cover pre-tax line arithmetic. Tax, shipping, overall discounts, contracts and approval
        decisions are outside this check.
      </div>
      <p className="hint">
        {config.ocr ? 'Local OCR is installed.' : 'OCR is not installed.'} The app sends your file to its
        local process on this computer. It has no cloud upload, analytics or document database.
      </p>
      <div className="modal-actions">
        <button className="btn primary" onClick={props.close}>
          Back to work <ArrowRight />
        </button>
      </div>
    </Modal>
  )
}

export function ProofDialog({
  data,
  run,
  inspect,
  ...props
}: DialogProps & { data: Bundle; run: () => void; inspect: (index: number) => void }) {
  const ev = data.report.evidence
  const original = data.review.source
  const other = data.review.verification
  const differences = ev?.rows.filter((r) => r.status !== 'agree')
  return (
    <Modal
      {...props}
      title="Cross-check PDF text"
      subtitle={original.filename + ' · ' + plural(original.pages, 'page')}
      wide={!!ev}
    >
      {!ev ? (
        <>
          <div className="proof-intro">
            <ScanText />
            <div>
              <h3>Read the same pages a second way</h3>
              <p>
                The text inside a PDF can disagree with the visible page. This check uses local OCR and pairs
                lines by their position on the page.
              </p>
            </div>
          </div>
          <p className="hint">
            This can take a few seconds per page. Your current values and edits stay in place. Inspect
            differences before making a change.
          </p>
          <div className="modal-actions">
            <button className="btn" onClick={props.close}>
              Cancel
            </button>
            <button className="btn primary" onClick={run}>
              <ScanText />
              Run local OCR
            </button>
          </div>
        </>
      ) : (
        <>
          <div className="proof-summary">
            <span>
              <b>{ev.agreed}</b> Agree
            </span>
            <span>
              <b>{ev.different}</b> Different
            </span>
            <span>
              <b>{ev.uncertain + ev.unresolved}</b> Uncertain
            </span>
            <span>
              <b>{ev.unpaired.length}</b> OCR only
            </span>
          </div>
          <div className="hint">
            Printed subtotal from PDF text <b>{original.subtotal || 'Unavailable'}</b> · From OCR{' '}
            <b>{ev.subtotal || 'Unavailable'}</b>
          </div>
          {!!ev.warnings.length && (
            <div className="alert">
              <AlertTriangle />
              {ev.warnings.join(' ')}
            </div>
          )}
          <div className="proof-list">
            {differences?.map((d) => {
              const r = data.report.rows[d.index]
              return (
                <div className="proof-result" key={d.index}>
                  <div className="subheading">
                    <strong>{r.original.item || 'Missing item'}</strong>
                    <button className="text-btn" onClick={() => inspect(d.index)}>
                      Inspect line {d.index + 1}
                      <ArrowRight />
                    </button>
                  </div>
                  <small>
                    {refText(r, original)}
                    {d.confidence !== null ? ' · OCR score ' + (100 * d.confidence).toFixed(1) + '%' : ''}
                  </small>
                  {d.changed.length ? (
                    <table>
                      <thead>
                        <tr>
                          <th>Field</th>
                          <th>PDF text</th>
                          <th>Page OCR</th>
                        </tr>
                      </thead>
                      <tbody>
                        {d.changed.map((k) => (
                          <tr key={k}>
                            <td>{labels[k]}</td>
                            <td>{r.original[k] || '—'}</td>
                            <td>{d.values[k] || '—'}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  ) : (
                    <p>{d.message}</p>
                  )}
                </div>
              )
            })}
            {ev.unpaired.map((j) => {
              const raw = other!.rows[j]
              return (
                <div className="proof-result" key={j + 'ocr'}>
                  <b>
                    OCR only · Page {raw.page} · Line {raw.line}
                  </b>
                  <p>{raw.cells.join(' · ')}</p>
                </div>
              )
            })}
            {!differences?.length && !ev.unpaired.length && (
              <div className="privacy-line">
                <Check />
                All paired rows agree on the compared fields.
              </div>
            )}
          </div>
          <p className="hint">
            These results compare the original extraction before edits. Names ignore spacing. Both methods can
            miss the same row.
          </p>
          <div className="modal-actions">
            <button className="btn primary" onClick={props.close}>
              Done
            </button>
          </div>
        </>
      )}
    </Modal>
  )
}
