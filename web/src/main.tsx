import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import "@fontsource-variable/cormorant-garamond/wght.css";
import "@fontsource-variable/source-sans-3/wght.css";
import { CalculatorPage } from "./calculator/Calculator";
import "./index.css";
import { mount } from "./mount";
import { ScreenGuard } from "./shared/ScreenGuard";

// One screen: the calculator, with the model's statistics in its results tabs.
const queries = new QueryClient({
  defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } },
});

mount(
  <StrictMode>
    <QueryClientProvider client={queries}>
      <ScreenGuard>
        <CalculatorPage />
      </ScreenGuard>
    </QueryClientProvider>
  </StrictMode>,
);
