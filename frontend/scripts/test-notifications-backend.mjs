import { runIntegration } from './integration-backend.mjs';
await runIntegration({
  kind: 'notifications',
  port: 8008,
  config: 'playwright.notifications.config.js',
});
