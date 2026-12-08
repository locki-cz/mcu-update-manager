import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: './browser',
  fullyParallel: false,
  workers: 1,
  use: { baseURL: 'http://127.0.0.1:5190', channel: process.env.PW_CHANNEL || undefined,
    screenshot: 'only-on-failure', trace: 'retain-on-failure' },
  projects: [
    { name: 'wide', use: { viewport: { width: 2240, height: 1260 } } },
    { name: 'desktop', use: { viewport: { width: 1440, height: 900 } } },
    { name: 'mobile', use: { viewport: { width: 390, height: 844 } } },
    { name: 'compact', use: { viewport: { width: 320, height: 568 } } },
    { name: 'tablet', use: { viewport: { width: 1024, height: 768 } } },
    { name: 'landscape', use: { viewport: { width: 844, height: 390 } } },
  ],
  webServer: { command: 'pnpm run dev', url: 'http://127.0.0.1:5190',
    reuseExistingServer: !process.env.CI, timeout: 30000 },
})
