/** WP5-T05 – verifies AC-12 of specs/NUTRI-13.md (FR-18, NFR-10): pick a PDF → extract. */
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { ApiError, type ExtractResponse } from "../api/client";
import PlanUploadScreen from "./PlanUploadScreen";

const RESULT: ExtractResponse = {
  file_ref: "plans/u/p.pdf",
  source: "text",
  extraction_ms: 900,
  meal_slots: [],
  targets: [],
  restrictions: [],
  warnings: [],
};
const file = () => new File(["%PDF-1.4"], "plan.pdf", { type: "application/pdf" });

test("WP5-T05 / AC-12, FR-18: one file input that accepts PDFs only", () => {
  render(<PlanUploadScreen extract={vi.fn()} onExtracted={vi.fn()} onCancel={vi.fn()} />);
  const input = screen.getByLabelText(/choose your diet plan/i) as HTMLInputElement;
  expect(input.type).toBe("file");
  expect(input.accept).toBe("application/pdf");
});

test("WP5-T05 / AC-12: choosing a file extracts it immediately, once, and hands over the result", async () => {
  let resolve: (value: ExtractResponse) => void = () => {};
  const extract = vi.fn(() => new Promise<ExtractResponse>((r) => (resolve = r)));
  const onExtracted = vi.fn();
  render(<PlanUploadScreen extract={extract} onExtracted={onExtracted} onCancel={vi.fn()} />);
  const chosen = file();

  await userEvent.upload(screen.getByLabelText(/choose your diet plan/i), chosen);

  expect(screen.getByText(/reading your plan/i)).toBeInTheDocument();
  resolve(RESULT);
  await waitFor(() => expect(onExtracted).toHaveBeenCalledWith(RESULT, chosen));
  expect(extract).toHaveBeenCalledTimes(1);
  expect(extract).toHaveBeenCalledWith(chosen);
});

test("WP5-T05 / AC-12, NFR-10: an API error is shown inline with a retry action", async () => {
  const extract = vi
    .fn()
    .mockRejectedValue(new ApiError(503, "We couldn't read this diet plan right now. Please try again or upload a different PDF."));
  render(<PlanUploadScreen extract={extract} onExtracted={vi.fn()} onCancel={vi.fn()} />);

  await userEvent.upload(screen.getByLabelText(/choose your diet plan/i), file());

  expect(await screen.findByRole("alert")).toHaveTextContent(/couldn't read this diet plan/i);
  expect(screen.getByLabelText(/try another file/i)).toHaveAttribute("type", "file");
});
