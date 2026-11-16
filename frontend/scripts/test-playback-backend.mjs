import { runIntegration } from './integration-backend.mjs';
await runIntegration({
  kind: 'playback',
  port: 8005,
  config: 'playwright.playback.config.js',
});
