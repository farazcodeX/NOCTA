import { defineConfig } from '@playwright/test';
import base from './playwright.track.config';

export default defineConfig({
  ...base,
  testDir: './tests/real-staff-console',
  outputDir: './test-results-m11',
  timeout: 120_000,
  reporter: [['list']],
  use: {
    ...base.use,
    baseURL: 'http://127.0.0.1:5181',
    actionTimeout: 15_000,
    trace: 'off',
    screenshot: 'off',
    video: 'off',
  },
  webServer: {
    url: 'http://127.0.0.1:5181',
    command: 'npm run dev -- --host 127.0.0.1 --port 5181 --strictPort',
    reuseExistingServer: false,
    gracefulShutdown: { signal: 'SIGTERM', timeout: 5000 },
  },
});
