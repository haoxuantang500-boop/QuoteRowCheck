/** Regenerate the documentation from a running local app using only bundled samples. */
import { chromium, expect } from '@playwright/test'
import { mkdir } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'

const output = fileURLToPath(new URL('../docs/images/', import.meta.url))
await mkdir(output, { recursive: true })
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH })
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 902 }, reducedMotion: 'reduce' })
  const button = (name) => page.getByRole('button', { name, exact: true })
  const capture = async (name) => {
    await page.mouse.move(0, 0)
    await page.evaluate(() => document.fonts.ready)
    await page.screenshot({
      path: output + name + '.png',
      fullPage: name !== 'cross-check',
      animations: 'disabled',
    })
  }
  await page.goto('http://127.0.0.1:8765/')
  await expect(page.locator('.line-detail')).toContainText('Oak worktop')
  await page.locator('.paper img').evaluate((img) => img.decode())
  await capture('review')
  await button('Compare').click()
  await button('Try sample revision').click()
  await expect(page.locator('.diff-table tbody tr')).toHaveCount(5)
  await capture('compare')
  await page.reload()
  await button('Import quote').click()
  await page.getByRole('button', { name: /Text vs image/ }).click()
  await button('Cross-check').click()
  await button('Run local OCR').click()
  await expect(button('Inspect line 2')).toBeVisible({ timeout: 90000 })
  await capture('cross-check')
} finally {
  await browser.close()
}
