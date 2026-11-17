import { runIntegration } from './integration-backend.mjs';
await runIntegration({
  kind: 'library',
  port: 8006,
  config: 'playwright.library.config.js',
});
