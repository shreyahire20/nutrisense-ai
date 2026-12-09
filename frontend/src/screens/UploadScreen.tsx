/**
 * Meal photo upload (FR-05). Two tap targets: one opens the camera directly, the other the photo
 * library. A single input with `capture` would open only the camera on phones, so the library
 * input has none. Either way the photo is sent
 * for analysis as soon as it is chosen so a single-item meal stays inside the 15 s budget
 * (NFR-08). Errors are shown in plain words with a retry (NFR-10).
 */
import { useEffect, useId, useState, type ChangeEvent } from "react";
import type { AnalyzeResponse } from "../api/client";
import { Loading, Notice, Photo, Screen, UploadTarget } from "../ui";

interface Props {
  analyze: (file: File) => Promise<AnalyzeResponse>;
  onAnalyzed: (result: AnalyzeResponse, file: File) => void;
  onCancel: () => void;
}

export default function UploadScreen({ analyze, onAnalyzed, onCancel }: Props) {
  const cameraId = useId();
  const libraryId = useId();
  const [preview, setPreview] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    return () => {
      if (preview) URL.revokeObjectURL(preview);
    };
  }, [preview]);

  async function handleChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setError(null);
    setPreview(typeof URL.createObjectURL === "function" ? URL.createObjectURL(file) : null);
    setBusy(true);
    try {
      onAnalyzed(await analyze(file), file);
    } catch (err) {
      setError(err instanceof Error ? err.message : "We couldn't analyse this photo.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Screen
      title="Log a meal"
      back={{ label: "Cancel", onClick: onCancel }}
      subtitle="Take a photo of your plate. We'll list what we see for you to check."
    >
      <div className="stack">
        {preview && <Photo src={preview} alt="Your meal photo" />}

        {busy ? (
          <Loading>Looking at your plate…</Loading>
        ) : (
          <>
            {error && <Notice tone="error">{error}</Notice>}
            <UploadTarget
              htmlFor={cameraId}
              icon="camera"
              title={error ? "Take another photo" : "Take a photo"}
              hint="Opens your camera"
            />
            <input
              id={cameraId}
              type="file"
              accept="image/*"
              capture="environment"
              className="visually-hidden"
              onChange={handleChange}
            />
            <UploadTarget
              htmlFor={libraryId}
              icon="photo"
              title="Choose from library"
              hint="A photo you already took"
            />
            <input
              id={libraryId}
              type="file"
              accept="image/*"
              className="visually-hidden"
              onChange={handleChange}
            />
          </>
        )}
      </div>
    </Screen>
  );
}
