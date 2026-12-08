import { describe, expect, it } from "vitest";

import { shrinkImage } from "./shrinkImage";

describe("shrinkImage", () => {
  it("returns a small photo unchanged", async () => {
    const file = new File([new Uint8Array(1024)], "meal.jpg", { type: "image/jpeg" });
    expect(await shrinkImage(file)).toBe(file);
  });

  it("returns a large photo unchanged when it cannot be decoded", async () => {
    const file = new File([new Uint8Array(2048)], "meal.jpg", { type: "image/jpeg" });
    expect(await shrinkImage(file, 1024)).toBe(file);
  });
});
