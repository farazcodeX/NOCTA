import { runIntegration } from './integration-backend.mjs';
await runIntegration({
  kind: 'safety-center',
  port: 8010,
  config: 'playwright.safety-center.config.js',
});
