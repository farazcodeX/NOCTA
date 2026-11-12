import { runIntegration } from './integration-backend.mjs';
await runIntegration({
  kind: 'auth',
  port: 8002,
  config: 'playwright.auth.config.js',
});
