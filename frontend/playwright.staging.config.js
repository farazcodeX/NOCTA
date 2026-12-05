import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: './tests/private-staging',
  outputDir: process.env.NOCTA_STAGING_BROWSER_OUTPUT,
  workers: 1,
  reporter: 'list',
  use: {
    baseURL: process.env.NOCTA_STAGING_ORIGIN,
    browserName: 'chromium',
    launchOptions: { executablePath: process.env.CHROMIUM_EXECUTABLE_PATH },
  },
});
