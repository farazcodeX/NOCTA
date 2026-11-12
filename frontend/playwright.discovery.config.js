import { defineConfig } from '@playwright/test';
import base from './playwright.config';
export default defineConfig({
  ...base,
  webServer: base.webServer.map((server) => ({
    ...server,
    reuseExistingServer: false,
  })),
  use: { ...base.use, trace: 'off' },
  testDir: './tests/real-discovery',
});
