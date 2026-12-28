import { defineConfig } from '@playwright/test';

const isLiveRun =
  process.argv.some((arg) => arg.includes('@live')) ||
  process.env.RUN_LIVE_TESTS === '1';

export default defineConfig({
  testDir: './tests',
  timeout: 45_000,
  expect: {
    timeout: 12_000,
  },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  grepInvert: isLiveRun ? undefined : /@live/,
  globalSetup: './globalSetup.mjs',
  globalTeardown: './globalTeardown.mjs',
  reporter: [
    ['list'],
    ['html', { outputFolder: 'playwright-report', open: 'never' }],
    ['json', { outputFile: 'playwright-results.json' }],
  ],
  use: {
    baseURL: 'http://localhost:5175',
    headless: true,
    viewport: { width: 1280, height: 800 },
    actionTimeout: 15_000,
    navigationTimeout: 20_000,
    screenshot: 'only-on-failure',
    trace: 'retain-on-failure',
  },
  projects: [
    {
      name: 'chromium',
      use: { browserName: 'chromium' },
    },
  ],
});
