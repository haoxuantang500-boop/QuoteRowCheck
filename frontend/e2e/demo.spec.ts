import { expect, test } from '@playwright/test'
import { readFile } from 'node:fs/promises'
import path from 'node:path'

test('portable demo runs offline with all three cases and embedded downloads', async ({ page, context }) => {
  const external: string[] = []
  page.on('request', (r) => {
    if (/^https?:/.test(r.url())) external.push(r.url())
  })
  await context.setOffline(true)
  const html = await readFile(path.resolve('..', 'index.html'), 'utf8')
  await page.setContent(html)
  await expect(page.locator('.line-detail')).toContainText('Oak worktop')
  await page.getByRole('button', { name: 'Next flag' }).click()
  await expect(page.locator('.line-detail')).toContainText('Birch shelving')
  await page.getByRole('button', { name: /PDF vs OCR/ }).click()
  await expect(page.locator('.case-summary')).toContainText('3 / £375.00')
  await expect(page.locator('.case-summary')).toContainText('2 / £250.00')
  const pdf = page.waitForEvent('download')
  await page.getByRole('link', { name: 'Sample PDF' }).click()
  expect((await readFile(await (await pdf).path())).subarray(0, 4).toString()).toBe('%PDF')
  const book = page.waitForEvent('download')
  await page.getByRole('link', { name: 'Excel report' }).click()
  expect((await readFile(await (await book).path())).subarray(0, 2).toString()).toBe('PK')
  await page.getByRole('button', { name: /Revision/ }).click()
  await expect(page.locator('.diff-table tbody tr')).toHaveCount(5)
  await page.getByRole('button', { name: 'Show all items' }).click()
  await expect(page.locator('.diff-table tbody tr')).toHaveCount(13)
  await page
    .locator('.diff-table tbody tr')
    .filter({ hasText: 'Matte varnish' })
    .locator('.version-cell')
    .last()
    .click()
  await expect(page.locator('.line-detail')).toContainText('PW-109')
  await page.getByRole('button', { name: 'Back to changes' }).click()
  await page.getByRole('button', { name: 'Run locally' }).click()
  await expect(page.getByRole('dialog')).toContainText('Start.command')
  await page.keyboard.press('Escape')
  await page.setViewportSize({ width: 360, height: 800 })
  await page.getByRole('button', { name: /Line arithmetic/ }).click()
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  await expect(page.getByRole('link', { name: 'Give feedback on GitHub' })).toHaveCount(0)
  expect(external).toEqual([])
})

test('public demo supports direct case links and returns to the project', async ({ page }) => {
  const demo = await readFile(path.resolve('..', 'index.html'), 'utf8')
  await page.route(/\/QuoteRowCheck\/demo\/(?:\?[^#]+)?$/, (route) =>
    route.fulfill({
      status: 200,
      contentType: 'text/html; charset=utf-8',
      body: demo,
    }),
  )
  await page.goto('/QuoteRowCheck/demo/?private=unused#ocr')
  const feedback = page.getByRole('link', { name: 'Give feedback on GitHub' })
  const issue = 'https://github.com/haoxuantang500-boop/QuoteRowCheck/issues/new?template=demo-feedback.yml'
  await expect(feedback).toHaveAttribute('href', issue + '&example=PDF%20vs%20OCR')
  await expect(feedback).toHaveAttribute('rel', 'noreferrer')
  await expect(page.locator('.case-summary')).toContainText('3 / £375.00')
  await expect(page.getByRole('link', { name: 'GitHub', exact: true })).toHaveAttribute(
    'href',
    'https://github.com/haoxuantang500-boop/QuoteRowCheck',
  )
  await page.getByRole('button', { name: /Revision/ }).click()
  await expect(page).toHaveURL(/#revision$/)
  await page.reload()
  await expect(feedback).toHaveAttribute('href', issue + '&example=Revision')
  await expect(page.locator('.diff-table tbody tr')).toHaveCount(5)
  await page.getByRole('button', { name: 'Run locally' }).click()
  await expect(page.getByRole('link', { name: /source release/ })).toHaveAttribute(
    'href',
    /\/releases\/latest$/,
  )
  await page.keyboard.press('Escape')
  await expect(page.getByRole('link', { name: 'QuoteRowCheck home' })).toHaveAttribute('href', '../')
  for (const width of [320, 360, 375, 720, 1024, 1440]) {
    await page.setViewportSize({ width, height: 812 })
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  }
  await page.getByRole('button', { name: /Line arithmetic/ }).click()
  await expect(feedback).toHaveAttribute('href', issue + '&example=Line%20arithmetic')
})
