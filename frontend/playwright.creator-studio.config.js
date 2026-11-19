import { defineConfig } from '@playwright/test';
import base from './playwright.track.config';
export default defineConfig({
  ...base,
  testDir: './tests/real-creator-studio',
  outputDir: './test-results-m9',
  reporter: [
    ['list'],
    ['html', { open: 'never', outputFolder: 'playwright-report-m9' }],
  ],
  timeout: 180000,
  use: { ...base.use, baseURL: 'http://127.0.0.1:5179', actionTimeout: 15000 },
  webServer: [
    {
      command: 'npm run dev -- --host 127.0.0.1 --port 5179 --strictPort',
      url: 'http://127.0.0.1:5179',
      reuseExistingServer: false,
    },
  ],
});
