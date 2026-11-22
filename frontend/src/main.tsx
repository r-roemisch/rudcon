import "@fontsource-variable/overpass";
import "@fontsource-variable/source-serif-4";
import "./styles.css";
import "./desk.css";
import "./screens.css";

import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { createBrowserRouter, RouterProvider } from "react-router";

import { App } from "./App";

// A data router, so a form with unsaved text can ask before the Author leaves it
// (useLeaveGuard). The screens themselves are App's own routes.
const router = createBrowserRouter([{ path: "*", element: <App /> }]);

const root = document.getElementById("root");
if (root) {
  createRoot(root).render(
    <StrictMode>
      <RouterProvider router={router} />
    </StrictMode>,
  );
}
