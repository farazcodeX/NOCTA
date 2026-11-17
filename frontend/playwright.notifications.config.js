import { defineConfig } from '@playwright/test';
import base from './playwright.track.config';
export default defineConfig({
  ...base,
  timeout: 120000,
  testDir: './tests/real-notifications',
});
