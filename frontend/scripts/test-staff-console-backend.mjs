import { runIntegration } from './integration-backend.mjs';
await runIntegration({
  kind: 'staff-console',
  port: 8011,
  config: 'playwright.staff-console.config.js',
});
