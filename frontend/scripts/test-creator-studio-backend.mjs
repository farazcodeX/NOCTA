import { runIntegration } from './integration-backend.mjs';
await runIntegration({
  kind: 'creator-studio',
  port: 8009,
  config: 'playwright.creator-studio.config.js',
});
