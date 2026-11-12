import { runIntegration } from './integration-backend.mjs';
await runIntegration({
  kind: 'track',
  port: 8004,
  config: 'playwright.track.config.js',
});
