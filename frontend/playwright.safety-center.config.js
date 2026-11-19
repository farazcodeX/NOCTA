import { defineConfig } from '@playwright/test';
import base from './playwright.track.config';

export default defineConfig({
  ...base,
  testDir: './tests/real-safety-center',
  timeout: 90_000,
  use: { ...base.use, actionTimeout: 15_000 },
});
