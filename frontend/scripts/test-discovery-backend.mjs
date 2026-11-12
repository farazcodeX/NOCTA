import { runIntegration } from './integration-backend.mjs';
await runIntegration({
  kind: 'discovery',
  port: 8003,
  config: 'playwright.discovery.config.js',
});
