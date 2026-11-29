import { StrictMode } from "react";
import { CalculatorPage } from "./calculator/Calculator";
import "./calculator/calculator.css";
import { mount } from "./mount";

mount(
  <StrictMode>
    <CalculatorPage />
  </StrictMode>,
);
