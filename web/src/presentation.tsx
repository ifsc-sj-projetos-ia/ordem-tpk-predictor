import { StrictMode } from "react";
import { mount } from "./mount";
import { PresentationPage } from "./presentation/PresentationPage";
import "./presentation/presentation.css";

mount(
  <StrictMode>
    <PresentationPage />
  </StrictMode>,
);
