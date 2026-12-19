import { defineConfig } from '@playwright/test'

const port = 8876
const baseURL = 'http://127.0.0.1:' + port
export default defineConfig({
  testDir: './e2e',
  timeout: 45000,
  workers: 1,
  expect: { timeout: 8000 },
  use: {
    baseURL,
    browserName: 'chromium',
    viewport: { width: 1366, height: 768 },
    launchOptions: { executablePath: process.env.CHROMIUM_PATH },
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  webServer: {
    command: (process.env.PYTHON || 'python') + ' -m quoterowcheck serve --port ' + port,
    cwd: '..',
    url: baseURL + '/api/health',
    reuseExistingServer: false,
    timeout: 45000,
  },
})
