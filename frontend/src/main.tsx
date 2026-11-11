import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { RouterProvider } from 'react-router-dom';
import { Providers } from './app/Providers';
import { router } from './app/router';
import { getApiOrigin } from './api/config';
import './styles/base.css';

const root = createRoot(document.getElementById('root')!);
try {
  getApiOrigin();
  root.render(
    <StrictMode>
      <Providers>
        <RouterProvider router={router()} />
      </Providers>
    </StrictMode>,
  );
} catch {
  root.render(
    <main className="standalone-state">
      <h1>NOCTA is unavailable</h1>
      <p>
        The application configuration could not be loaded. Please contact
        support.
      </p>
    </main>,
  );
}
