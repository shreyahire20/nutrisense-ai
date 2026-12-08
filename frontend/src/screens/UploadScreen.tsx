/**
 * Meal photo upload (FR-05). One tap target opens the camera or file picker; the photo is sent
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
  const inputId = useId();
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
              htmlFor={inputId}
              icon="camera"
              title={error ? "Try another photo" : "Take or choose a photo"}
              hint="Camera or photo library"
            />
            <input
              id={inputId}
              type="file"
              accept="image/*"
              capture="environment"
              className="visually-hidden"
              onChange={handleChange}
            />
          </>
        )}
      </div>
    </Screen>
  );
}
