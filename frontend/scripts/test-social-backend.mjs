import { runIntegration } from './integration-backend.mjs';
await runIntegration({
  kind: 'social',
  port: 8007,
  config: 'playwright.social.config.js',
});
