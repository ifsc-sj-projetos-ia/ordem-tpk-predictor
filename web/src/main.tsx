import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createBrowserRouter, RouterProvider } from "react-router";
import { CalculatorPage } from "./calculator/Calculator";
import "./index.css";
import { ModelPage } from "./model/ModelPage";
import { mount } from "./mount";

// The Python server serves web/dist as plain files and falls back to index.html; the router
// picks the screen from the path.
const router = createBrowserRouter([
  { path: "/", element: <CalculatorPage /> },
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
