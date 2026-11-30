import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { ScreenGuard } from "./ScreenGuard";

let broken = true;
function Fragile() {
  if (broken) throw new Error("frame out of range");
  return <p>calculadora</p>;
}

it("shows a way back instead of a blank page, logs the error and recovers", () => {
  const log = vi.spyOn(console, "error").mockImplementation(() => {});
  render(
    <ScreenGuard>
      <Fragile />
    </ScreenGuard>,
  );
  expect(screen.getByRole("alert")).toHaveTextContent("Algo quebrou na tela.");
  expect(log).toHaveBeenCalledWith("screen crashed", expect.any(Error), expect.any(String));
  broken = false;
  fireEvent.click(screen.getByRole("button", { name: "Tentar de novo" }));
  expect(screen.getByText("calculadora")).toBeInTheDocument();
  log.mockRestore();
});
