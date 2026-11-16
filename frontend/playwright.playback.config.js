import { defineConfig } from '@playwright/test';
import base from './playwright.track.config';
export default defineConfig({ ...base, testDir: './tests/real-playback' });
