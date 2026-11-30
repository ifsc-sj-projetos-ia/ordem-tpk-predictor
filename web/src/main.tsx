import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createBrowserRouter, RouterProvider } from "react-router";
import { CalculatorPage } from "./calculator/Calculator";
import "./index.css";
import { ModelPage } from "./model/ModelPage";
import { mount } from "./mount";
import { PresentationPage } from "./presentation/PresentationPage";

// Both HTML entries (index.html and apresentacao/index.html) load this bundle, so the Python
// server can serve web/dist as plain files; the router picks the screen from the path.
const router = createBrowserRouter([
  { path: "/", element: <CalculatorPage /> },
  { path: "/apresentacao", element: <PresentationPage /> },
  { path: "/modelo", element: <ModelPage /> },
  { path: "*", element: <CalculatorPage /> },
]);

const queries = new QueryClient({
  defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } },
});

mount(
  <StrictMode>
    <QueryClientProvider client={queries}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  </StrictMode>,
);
