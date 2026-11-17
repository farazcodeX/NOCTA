import { defineConfig } from '@playwright/test';
import base from './playwright.track.config';
export default defineConfig({
  ...base,
  timeout: 240000,
  testDir: './tests/real-refinement',
});
