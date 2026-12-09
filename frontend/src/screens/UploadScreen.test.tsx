/** WP3-T06 – verifies AC-10 of specs/NUTRI-11.md (FR-05, NFR-09, NFR-10): pick → analyse. */
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { ApiError } from "../api/client";
import UploadScreen from "./UploadScreen";

const RESULT = { image_ref: "meals/u/p.jpg", analysis_ms: 900, items: [] };
const file = () => new File([new Uint8Array([0xff, 0xd8, 0xff])], "plate.jpg", { type: "image/jpeg" });

test("WP3-T06 / AC-10, FR-05: camera and photo-library inputs, no text inputs", () => {
  render(<UploadScreen analyze={vi.fn()} onAnalyzed={vi.fn()} onCancel={vi.fn()} />);
  const camera = screen.getByLabelText(/take a photo/i) as HTMLInputElement;
  expect(camera.type).toBe("file");
  expect(camera.accept).toBe("image/*");
  expect(camera.getAttribute("capture")).toBe("environment");
  // No `capture` on the library input, or phones open only the camera.
  const library = screen.getByLabelText(/choose from library/i) as HTMLInputElement;
  expect(library.type).toBe("file");
  expect(library.accept).toBe("image/*");
  expect(library.hasAttribute("capture")).toBe(false);
  expect(document.querySelectorAll("input:not([type=file]), textarea")).toHaveLength(0);
});

test("FR-05: a photo chosen from the library is analysed like a camera photo", async () => {
  const analyze = vi.fn().mockResolvedValue(RESULT);
  const onAnalyzed = vi.fn();
  render(<UploadScreen analyze={analyze} onAnalyzed={onAnalyzed} onCancel={vi.fn()} />);
  const chosen = file();

  await userEvent.upload(screen.getByLabelText(/choose from library/i), chosen);

  await waitFor(() => expect(onAnalyzed).toHaveBeenCalledWith(RESULT, chosen));
  expect(analyze).toHaveBeenCalledWith(chosen);
});

test("WP3-T06 / AC-10, NFR-08: choosing a file analyses it immediately, once, and hands over the result", async () => {
  let resolve: (value: typeof RESULT) => void = () => {};
  const analyze = vi.fn(() => new Promise<typeof RESULT>((r) => (resolve = r)));
  const onAnalyzed = vi.fn();
  render(<UploadScreen analyze={analyze} onAnalyzed={onAnalyzed} onCancel={vi.fn()} />);
  const chosen = file();

  await userEvent.upload(screen.getByLabelText(/take a photo/i), chosen);

  expect(screen.getByText(/looking at your plate/i)).toBeInTheDocument();
  resolve(RESULT);
  await waitFor(() => expect(onAnalyzed).toHaveBeenCalledWith(RESULT, chosen));
  expect(analyze).toHaveBeenCalledTimes(1);
  expect(analyze).toHaveBeenCalledWith(chosen);
});

test("WP3-T06 / AC-10, NFR-10: an API error is shown inline with a retry action", async () => {
  const analyze = vi
    .fn()
    .mockRejectedValue(new ApiError(503, "We couldn't analyse this photo right now. Please try again."));
  render(<UploadScreen analyze={analyze} onAnalyzed={vi.fn()} onCancel={vi.fn()} />);

  await userEvent.upload(screen.getByLabelText(/take a photo/i), file());

  expect(await screen.findByRole("alert")).toHaveTextContent(/couldn't analyse this photo/i);
  expect(screen.getByLabelText(/take another photo/i)).toHaveAttribute("type", "file");
});
