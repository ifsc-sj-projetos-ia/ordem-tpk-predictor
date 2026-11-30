import "@testing-library/jest-dom/vitest";
import { configure } from "@testing-library/react";

// The calculator now renders its results tabs (charts and what-if sweeps) on every test, so a
// busy machine needs more than the 1 s default before the first answer shows.
configure({ asyncUtilTimeout: 4000 });
