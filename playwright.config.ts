import { defineConfig, devices } from '@playwright/test'

export default defineConfig({
  testDir: './tests',
  workers: 1,
  retries: 0,
  timeout: 45_000,
  use: {
    ...devices['Desktop Chrome'],
    channel: process.env.SKILLEXPIRY_TEST_BROWSER_CHANNEL,
    baseURL: 'http://127.0.0.1:5190',
  },
})
