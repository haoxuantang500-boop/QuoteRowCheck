export const labels = {
  item: 'Item',
  qty: 'Quantity',
  price: 'Unit price',
  amount: 'Amount',
  sku: 'Item code',
  unit: 'Unit',
  discount: 'Discount',
  currency: 'Currency',
} as const
export type Field = keyof typeof labels
export const fields = Object.keys(labels) as Field[]
export const required = fields.slice(0, 4)
export type Amount = string | null
export type Values = Partial<Record<Field, string>>
export type Mapping = Partial<Record<Field, number>>
export type Status = 'match' | 'review' | 'mismatch' | 'excluded'
export type Match = 'added' | 'removed' | 'changed' | 'ambiguous' | 'unchanged'
export type Criteria = 'auto' | 'sku' | 'item'
export type Format = 'xlsx' | 'csv' | 'json'
export type Mode = 'auto' | 'always' | 'never'
export type Side = 'original' | 'revision'
export type Settings = { currency: string; number_style: 'auto' | 'dot' | 'comma' }
export type Edit = { values: Values; note: string; verified: boolean; excluded: boolean }
export type Config = {
  version: string
  ocr: boolean
  currencies: string[]
  samples: Record<string, string>
  max_pages: number
  max_rows: number
  max_bytes: number
}
export type Source = {
  filename: string
  fingerprint: string
  kind: 'pdf' | 'csv' | 'image' | 'xlsx'
  method: string
  headers: string[]
  sheets: string[]
  sheet: string
  pages: number
  subtotal: string
  numeric_subtotal: boolean
  warnings: string[]
  hints: string[]
  rows: Array<{
    cells: string[]
    numeric_columns: number[]
    page: number
    line: number
    bbox: [number, number, number, number] | null
    confidence: number | null
    flags: string[]
  }>
}
export type Review = {
  source: Source
  verification?: Source | null
  mapping: Mapping
  settings: Settings
  edits: Record<number, Edit>
}
export type Line = {
  index: number
  page: number
  line: number
  status: Status
  issues: string[]
  expected: Amount
  gap: Amount
  original: Values
  values: Values
  applied_discount: Amount
  changed: Field[]
  parsed: Record<'qty' | 'price' | 'amount', Amount>
}
export type Summary = {
  total: number
  checked: number
  mismatches: number
  review: number
  matches: number
  excluded: number
  edited: number
  quoted: Amount
  calculated: Amount
  difference: Amount
  over: Amount
  under: Amount
  subtotal: Amount
  printed_gap: Amount
}
export type EvidenceLine = {
  index: number
  ocr_index: number | null
  status: 'agree' | 'different' | 'uncertain' | 'missing' | 'ambiguous' | 'incomplete'
  changed: Field[]
  values: Values
  confidence: number | null
  message: string
}
export type Evidence = {
  rows: EvidenceLine[]
  unpaired: number[]
  warnings: string[]
  different: number
  agreed: number
  uncertain: number
  unresolved: number
  subtotal: string
}
export type Report = {
  evidence?: Evidence | null
  rows: Line[]
  currency: string
  precision: number
  style: string
  warnings: string[]
  needs_review: boolean
  missing: Field[]
  summary: Summary
}
export type Bundle = {
  review: Review
  previews: string[]
  report: Report
  sample?: string
  file?: File
  restored?: boolean
  dirty?: boolean
}
export type Pair = {
  key: string
  match: Match
  changed: (Field | 'calculation')[]
  delta: Amount
  before: number[]
  after: number[]
}
export type Comparison = {
  by: 'item' | 'sku'
  rows: Pair[]
  counts: Record<Match, number>
  total_change: Amount
  same_currency: boolean
}
export type ImportOptions = { ocr: Mode; header_row: string; sheet: string }
export const defaults: ImportOptions = { ocr: 'auto', header_row: '0', sheet: '' }
export const flagged = (row: Line) => row.status === 'review' || row.status === 'mismatch'
export const statusLabel: Record<Status, string> = {
  match: 'Matches',
  review: 'Review',
  mismatch: 'Mismatch',
  excluded: 'Excluded',
}
export const extensionList = '.pdf,.csv,.tsv,.xlsx,.png,.jpg,.jpeg,.json'
export const compact = (name: string) => name.replace(/\.[a-zA-Z0-9]+$/, '').slice(0, 100)
export const plural = (n: number, word: string) =>
  n.toLocaleString('en-US') + ' ' + word + (n === 1 ? '' : 's')
export const preferred = (data: Bundle) => data.report.rows.find(flagged)?.index ?? 0

// Format the original decimal digits. Large amounts must never go through Number.
const symbols: Record<string, string> = {
  USD: '$',
  EUR: '€',
  GBP: '£',
  JPY: '¥',
  CNY: 'CN¥',
  INR: '₹',
  AUD: 'A$',
  CAD: 'C$',
  NZD: 'NZ$',
  KRW: '₩',
  HKD: 'HK$',
  SGD: 'S$',
  BRL: 'R$',
  TWD: 'NT$',
  THB: '฿',
  TRY: '₺',
  VND: '₫',
}
export function amount(text: Amount, report: Report, signed = false, bare = false, price = false) {
  if (text === null || text === '') return '—'
  const [whole, fraction = ''] = text.replace(/^-/, '').split('.')
  const decimals = price ? fraction.replace(/0+$/, '') : fraction
  const sign =
    /^0+$/.test(whole) && !/[1-9]/.test(fraction) ? '' : text.startsWith('-') ? '−' : signed ? '+' : ''
  const code = bare ? '' : (symbols[report.currency] ?? report.currency + '\u00a0')
  const tail = decimals.padEnd(report.precision, '0')
  return sign + code + whole.replace(/\B(?=(\d{3})+(?!\d))/g, ',') + (tail ? '.' + tail : '')
}
export function refText(row: Line, source: Source) {
  return source.kind === 'pdf' || source.kind === 'image'
    ? 'Page ' + row.page + ' · Line ' + row.line
    : 'Row ' + row.line
}
export function errorText(error: unknown) {
  if (error instanceof TypeError && /fetch|network/i.test(error.message))
    return 'The local app is offline. Start QuoteRowCheck on this computer and retry.'
  return error instanceof Error ? error.message : 'Something went wrong. Check the file and try again.'
}
async function call(path: string, request?: RequestInit) {
  const res = await fetch('/api/' + path, request)
  if (!res.ok) {
    const body = await res.json().catch(() => ({}))
    throw new Error(
      typeof body.detail === 'string'
        ? body.detail
        : 'Unable to complete this request. Check the file and try again.',
    )
  }
  return res
}
function json(data: unknown): RequestInit {
  return { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) }
}
export async function getConfig(): Promise<Config> {
  return (await call('config')).json()
}
export async function sample(name: string, mode: Mode = 'auto'): Promise<Bundle> {
  const data: Bundle = await (await call('sample/' + encodeURIComponent(name) + '?ocr=' + mode)).json()
  return { ...data, sample: name }
}
export async function upload(file: File, options = defaults): Promise<Bundle> {
  const restored = /\.json$/i.test(file.name)
  if (file.size > (restored ? 48 : 12) * 1024 * 1024)
    throw new Error(restored ? 'Use a saved report under 48 MiB.' : 'Choose a file of 12 MiB or less.')
  const body = new FormData()
  body.append('file', file)
  Object.entries(options).forEach(([key, value]) => body.append(key, value || ''))
  const data: Bundle = await (await call('import', { method: 'POST', body })).json()
  return { ...data, file, restored }
}
export async function check(review: Review): Promise<Report> {
  return (await call('check', json(review))).json()
}
export async function compare(before: Review, after: Review, by: Criteria): Promise<Comparison> {
  return (await call('compare', json({ before, after, by }))).json()
}
export async function download(path: string, body: unknown, filename: string) {
  const blob = await (await call(path, json(body))).blob()
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = filename.replace(/[\\/:*?"<>|\u0000-\u001F]/g, '_')
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(a.href), 8000)
}
