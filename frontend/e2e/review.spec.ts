import { expect, test, type Page } from '@playwright/test'
import { readFile } from 'node:fs/promises'
import path from 'node:path'

const sample = (name: string) => path.resolve('..', 'quoterowcheck', 'samples', name)
const btn = (page: Page, name: string) => page.getByRole('button', { name, exact: true })
const input = (page: Page, name: string) => page.getByRole('textbox', { name, exact: true })
const row = (page: Page, n: number) => page.locator('[data-line="' + (n - 1) + '"]')
const dialog = (page: Page) => page.getByRole('dialog')

test.beforeEach(async ({ page }) => {
  await page.goto('/')
  await expect(row(page, 2)).toBeVisible()
})
test('offsetting errors link both pages and exact source regions', async ({ page }) => {
  await expect(page.getByText('2 flagged')).toBeVisible()
  await expect(page.locator('.net')).toContainText('£0.00')
  await expect(page.locator('.paper .region.active')).toHaveAttribute('aria-label', 'Show line 2')
  await btn(page, 'Next flag').click()
  await expect(page.getByAltText('Page 2 of materials.pdf')).toBeVisible()
  await expect(row(page, 8)).toHaveAttribute('aria-selected', 'true')
  await expect(page.locator('.line-detail')).toContainText('£288.00')
  await btn(page, 'Show line 7').click()
  await expect(row(page, 7)).toHaveAttribute('aria-selected', 'true')
  await btn(page, 'Previous page').click()
  await btn(page, 'Zoom in').click()
  await expect(page.locator('.zoom')).toHaveText('115%')
  await btn(page, 'Expand source').click()
  await page.keyboard.press('Escape')
  await expect(btn(page, 'Expand source')).toBeVisible()
  await page.getByRole('button', { name: /Flagged 2/ }).click()
  await expect(page.locator('[data-line]')).toHaveCount(2)
  await btn(page, 'Search line items').click()
  await input(page, 'Search line items').fill('PW-108')
  await expect(page.locator('[data-line]')).toHaveCount(1)
  await row(page, 8).click()
  await expect(page.locator('.source-footer')).toContainText('Page 2')
})
test('settings, edits, exclusion and reset keep original cells', async ({ page }) => {
  await btn(page, 'Edit line').click()
  await input(page, 'Amount').fill('250.00')
  await expect(dialog(page)).toContainText('275.00')
  await input(page, 'Review note').fill('Price agreed with vendor')
  await btn(page, 'Save review').click()
  await expect(dialog(page)).toBeHidden()
  await expect(page.locator('.metrics')).toContainText('1 flagged')
  await expect(page.locator('.alerts')).toContainText('printed subtotal')
  await expect(page.locator('.line-detail')).toContainText('Price agreed')
  await btn(page, 'Edit line').click()
  await btn(page, 'Reset line').click()
  await expect(page.locator('.metrics')).toContainText('2 flagged')
  await btn(page, 'Edit line').click()
  await page.getByLabel(/Exclude this line/).check()
  await expect(btn(page, 'Save review')).toBeDisabled()
  await input(page, 'Review note').fill('Optional item')
  await btn(page, 'Save review').click()
  await expect(page.locator('.metrics')).toContainText('1 excluded')
  await btn(page, 'Settings').click()
  await page.getByLabel('Map Amount').selectOption('4')
  await expect(btn(page, 'Apply settings')).toBeDisabled()
  await expect(dialog(page)).toContainText('Assign each column only once')
  await btn(page, 'Cancel').click()
})
test('real CSV upload, column mapping and recoverable invalid file', async ({ page }) => {
  await btn(page, 'Import quote').click()
  await page.getByTestId('quote-file').setInputFiles({
    name: 'sample.csv',
    mimeType: 'text/csv',
    buffer: Buffer.from('Part name;Pieces;Cost each;Sum\nBoard;2;10,00;25,00\n'),
  })
  await btn(page, 'Open and check').click()
  await expect(page.getByRole('heading', { name: 'sample.csv' })).toBeVisible()
  await btn(page, 'Map columns').click()
  for (const [i, field] of ['Item', 'Quantity', 'Unit price', 'Amount'].entries())
    await page.getByLabel('Map ' + field, { exact: true }).selectOption(String(i))
  await dialog(page).getByLabel('Currency', { exact: true }).selectOption('EUR')
  await btn(page, 'Apply settings').click()
  await expect(page.locator('.net')).toContainText('+€5.00')
  await expect(page.locator('.raw-table')).toContainText('25,00')
  await btn(page, 'Import quote').click()
  await page.getByTestId('quote-file').setInputFiles({
    name: 'unreadable.pdf',
    mimeType: 'application/pdf',
    buffer: Buffer.from('This is not a PDF'),
  })
  await btn(page, 'Open and check').click()
  await expect(page.getByRole('alert')).toContainText('Could not read')
  await btn(page, 'Close dialog').click()
  await expect(page.locator('.net')).toContainText('+€5.00')
})
test('Excel, CSV and resumable JSON downloads', async ({ page }) => {
  await btn(page, 'Edit line').click()
  await input(page, 'Review note').fill('Follow up on Monday.')
  await btn(page, 'Save review').click()
  for (const title of ['Excel workbook', 'CSV table', 'Saved review']) {
    await btn(page, 'Export report').click()
    const dl = page.waitForEvent('download')
    await dialog(page)
      .getByRole('button', { name: new RegExp(title) })
      .click()
    const file = await dl
    const bytes = await readFile(await file.path())
    expect(bytes.length).toBeGreaterThan(100)
    if (title === 'Excel workbook') expect(bytes.subarray(0, 2).toString()).toBe('PK')
    if (title === 'CSV table') expect(bytes.toString()).toContain('Follow up on Monday.')
    if (title === 'Saved review') {
      expect(JSON.parse(bytes.toString()).review.edits['1'].note).toBe('Follow up on Monday.')
      await btn(page, 'Import quote').click()
      await page
        .getByTestId('quote-file')
        .setInputFiles({ name: file.suggestedFilename(), mimeType: 'application/json', buffer: bytes })
      await btn(page, 'Resume review').click()
      await expect(page.locator('.raw-table')).toBeVisible()
      await expect(page.locator('.line-detail')).toContainText('Follow up on Monday.')
      await page.getByTestId('original-file').setInputFiles(sample('revision.pdf'))
      await expect(page.getByRole('alert')).toContainText('differs from the saved source')
      await page.getByTestId('original-file').setInputFiles(sample('materials.pdf'))
      await expect(page.getByAltText('Page 1 of materials.pdf')).toBeVisible()
      await expect(page.locator('.line-detail')).toContainText('Follow up on Monday.')
    }
  }
})
test('compare a revision, download and inspect the changed source', async ({ page }) => {
  await btn(page, 'Compare').click()
  await btn(page, 'Try sample revision').click()
  await expect(page.locator('.changes')).toContainText('−£5.00')
  await expect(page.locator('.diff-table tbody tr')).toHaveCount(5)
  await expect(page.getByText('Matte varnish', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: /Changed 3/ }).click()
  await expect(page.locator('.diff-table tbody tr')).toHaveCount(3)
  const dl = page.waitForEvent('download')
  await btn(page, 'Export changes').click()
  expect((await dl).suggestedFilename()).toBe('quote-changes.csv')
  await page
    .locator('.diff-table tr')
    .filter({ hasText: 'Matte varnish' })
    .locator('.version-cell')
    .last()
    .click()
  await expect(page.getByRole('heading', { name: 'revision.pdf' })).toBeVisible()
  await expect(page.locator('.line-detail')).toContainText('PW-109')
  await btn(page, 'Back to comparison').click()
  await page.getByLabel('Match by').selectOption('item')
  await expect(page.locator('.change-header')).toContainText('Matched by item ')
})
test('only loopback resources are loaded when reading a real PDF', async ({ page, baseURL }) => {
  const remote: string[] = []
  page.on('request', (request) => {
    if (!request.url().startsWith(baseURL!) && !request.url().startsWith('data:')) remote.push(request.url())
  })
  await page.reload()
  await btn(page, 'Import quote').click()
  await page.getByTestId('quote-file').setInputFiles(sample('quote.pdf'))
  await btn(page, 'Open and check').click()
  await expect(page.locator('.net')).toContainText('+$10.00')
  await expect(page.getByAltText('Page 1 of quote.pdf')).toBeVisible()
  expect(remote).toEqual([])
})
test('mobile and notebook layouts fit without overlapping filters', async ({ page }) => {
  for (const width of [320, 360, 390, 440, 768, 1024, 1280, 1440]) {
    await page.setViewportSize({ width, height: 768 })
    await expect(page.locator('.metrics')).toBeVisible()
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
    if (width >= 1024) {
      await expect(btn(page, 'Next flag')).toBeInViewport()
      await expect(btn(page, 'Edit line')).toBeInViewport()
    }
  }
  await page.setViewportSize({ width: 375, height: 812 })
  await btn(page, 'View source').click()
  await btn(page, 'Next page').click()
  await btn(page, 'Line items').click()
  await expect(row(page, 8)).toHaveAttribute('aria-selected', 'true')
  await btn(page, 'Compare').click()
  await btn(page, 'Try sample revision').click()
  await expect(page.locator('.diff-table')).toBeVisible()
  expect(
    await page.evaluate(() =>
      [...document.querySelectorAll('.change-filters button')].every(
        (el) => el.scrollWidth <= el.clientWidth + 1,
      ),
    ),
  ).toBe(true)
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
})

test('cross-check finds a conflicting searchable layer and keeps the original', async ({ page }) => {
  test.setTimeout(90000)
  const config = await (await page.request.get('/api/config')).json()
  test.skip(!config.ocr, 'Install the optional OCR extra')
  await btn(page, 'Import quote').click()
  await page.getByRole('button', { name: /Text vs image/ }).click()
  await expect(page.locator('.alerts')).toContainText('searchable text')
  await expect(page.locator('.metrics')).toContainText('£1,018.60')
  await btn(page, 'Cross-check').click()
  await btn(page, 'Run local OCR').click()
  await expect(dialog(page).getByText('Oak worktop', { exact: true })).toBeVisible({ timeout: 70000 })
  await expect(dialog(page).locator('table').first()).toContainText('250.00')
  await btn(page, 'Inspect line 2').click()
  await expect(page.locator('.line-detail')).toContainText('OCR differs')
  await btn(page, 'Edit line').click()
  await expect(btn(page, 'Save review')).toBeInViewport({ ratio: 0.98 })
  await btn(page, 'Copy quantity').click()
  await btn(page, 'Copy amount').click()
  await expect(input(page, 'Amount')).toHaveValue('250.00')
  await page.getByLabel(/checked the extraction/).check()
  await btn(page, 'Save review').click()
  await expect(page.locator('.metrics')).toContainText('£893.60')
  await btn(page, 'OCR results').click()
  await expect(dialog(page)).toContainText('375.00')
  await btn(page, 'Done').click()
  await btn(page, 'Export report').click()
  const downloading = page.waitForEvent('download')
  await dialog(page)
    .getByRole('button', { name: /Saved review/ })
    .click()
  const exported = await downloading
  const saved = JSON.parse((await readFile(await exported.path())).toString())
  expect(saved.review.source.rows[1].cells).toContain('375.00')
  expect(saved.review.edits['1'].values.amount).toBe('250.00')
  saved.report.summary.quoted = '99999.00'
  await btn(page, 'Import quote').click()
  await page.getByTestId('quote-file').setInputFiles({
    name: 'saved-review.json',
    mimeType: 'application/json',
    buffer: Buffer.from(JSON.stringify(saved)),
  })
  await btn(page, 'Resume review').click()
  await expect(page.locator('.metrics')).toContainText('£893.60')
  await btn(page, 'OCR results').click()
  await expect(dialog(page)).toContainText('375.00')
  await btn(page, 'Done').click()
  await page.getByTestId('original-file').setInputFiles(sample('layers.pdf'))
  await expect(page.getByAltText('Page 1 of layers.pdf')).toBeVisible()
  await expect(page.locator('.metrics')).toContainText('£893.60')
})

test('review the last line in a two-thousand-line CSV', async ({ page }) => {
  const lines = Array.from({ length: 2000 }, (_, i) =>
    ['Stock ' + (i + 1), 3, 7, i === 1999 ? 24 : 21].join(','),
  )
  await btn(page, 'Import quote').click()
  await page.getByTestId('quote-file').setInputFiles({
    name: 'long-quote.csv',
    mimeType: 'text/csv',
    buffer: Buffer.from(['Item,Qty,Unit price (USD),Amount', ...lines].join('\n')),
  })
  await btn(page, 'Open and check').click()
  await expect(page.locator('.line-detail')).toContainText('Stock 2000', { timeout: 18000 })
  await expect(row(page, 2000)).toBeInViewport()
  await expect(page.locator('.raw-table tr.selected')).toContainText('Stock 2000')
  await expect(page.locator('.net')).toContainText('+$3.00')
  await page.getByRole('button', { name: /Flagged 1/ }).click()
  await expect(page.locator('[data-line]')).toHaveCount(1)
})

test('percentage headers show the applied rate', async ({ page }) => {
  await btn(page, 'Import quote').click()
  await page.getByRole('button', { name: /Discounts in euros/ }).click()
  await expect(page.locator('.net')).toContainText('+€5.00')
  await expect(page.locator('.line-detail')).toContainText('less 5%')
})

test('compare rate and fixed discounts even when a line totals the same', async ({ page }) => {
  for (const revision of [false, true]) {
    if (revision) {
      await btn(page, 'Compare').click()
      await btn(page, 'Choose a quote to compare').click()
    } else await btn(page, 'Import quote').click()
    const label = revision ? 'Discount' : 'Discount %'
    const name = revision ? 'after.csv' : 'before.csv'
    await page.getByTestId('quote-file').setInputFiles({
      name,
      mimeType: 'text/csv',
      buffer: Buffer.from('Item,Qty,Unit price (USD),' + label + ',Amount\nPanel,1,100,5,95'),
    })
    await btn(page, 'Open and check').click()
    await expect(page.getByRole('dialog')).toBeHidden()
  }
  const delta = page.locator('.diff-table .change-values')
  await expect(delta).toContainText('Discount')
  await expect(delta).toContainText('5%')
  await expect(delta).toContainText('$5.00')
  await expect(page.locator('.delta-col').last()).toContainText('$0.00')
})

test('edit actions remain accessible on a short phone screen', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 667 })
  await btn(page, 'Edit line').click()
  await expect(btn(page, 'Save review')).toBeInViewport({ ratio: 0.98 })
  await input(page, 'Review note').fill('Review the original quantity.')
  await page.getByLabel(/checked the extraction/).check()
  await expect(btn(page, 'Save review')).toBeInViewport({ ratio: 0.98 })
  await btn(page, 'Save review').click()
  await expect(page.locator('.line-detail')).toContainText('Review the original quantity.')
})
