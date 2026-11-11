import { useState } from 'react';
import { createBrowserRouter, RouterProvider } from 'react-router-dom';
import { routeTree } from '../routes/route-tree';
import { Environment } from './Environment';
export default function Application() {
  const [router] = useState(() => createBrowserRouter(routeTree()));
  return (
    <Environment>
      <RouterProvider router={router} />
    </Environment>
  );
}
