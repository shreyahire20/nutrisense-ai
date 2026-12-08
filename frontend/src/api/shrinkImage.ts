/**
 * Keeps meal photos under the hosting platform's request limit. Vercel Functions accept at most
 * 4.5 MB per request (docs/DEPLOYMENT-VERCEL.md), while phone photos are often larger. A photo
 * above `maxBytes` is redrawn at most `maxSide` pixels on its long edge as a JPEG, which keeps
 * plenty of detail for food identification. Anything that cannot be shrunk (no canvas support,
 * a decode error) is returned unchanged and the API's own size check answers as before.
 */

export const SHRINK_ABOVE_BYTES = 3.5 * 1024 * 1024;

export async function shrinkImage(
  file: File,
  maxBytes: number = SHRINK_ABOVE_BYTES,
  maxSide = 2048,
): Promise<File> {
  if (file.size <= maxBytes || typeof createImageBitmap !== "function") return file;
  try {
    const bitmap = await createImageBitmap(file);
    const scale = Math.min(1, maxSide / Math.max(bitmap.width, bitmap.height));
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(bitmap.width * scale);
    canvas.height = Math.round(bitmap.height * scale);
    const context = canvas.getContext("2d");
    if (!context) return file;
    context.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    bitmap.close();
    const blob = await new Promise<Blob | null>((resolve) =>
      canvas.toBlob(resolve, "image/jpeg", 0.85),
    );
    if (!blob || blob.size >= file.size) return file;
    const name = file.name.replace(/\.[^.]+$/, "") + ".jpg";
    return new File([blob], name, { type: "image/jpeg" });
  } catch {
    return file;
  }
}
