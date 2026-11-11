import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import Application from './application/Application';
import { apiOrigin } from './services/origin';
import './styles/reset.css';
const root = createRoot(document.getElementById('nocta'));
try {
  apiOrigin(import.meta.env.VITE_API_ORIGIN, window.location.origin);
  root.render(
    <StrictMode>
      <Application />
    </StrictMode>,
  );
} catch {
  root.render(
    <main className="standalone">
      <h1>NOCTA is unavailable</h1>
      <p>
        The application configuration could not be loaded. Please contact
        support.
      </p>
    </main>,
  );
}
