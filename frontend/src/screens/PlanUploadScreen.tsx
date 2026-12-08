/**
 * Diet-plan PDF upload (FR-18). One tap target opens the file picker limited to PDFs; the file
 * is sent for extraction as soon as it is chosen. Errors are shown in plain words with a retry
 * (NFR-10).
 */
import { useId, useState, type ChangeEvent } from "react";
import type { ExtractResponse } from "../api/client";
import { Loading, Notice, Screen, UploadTarget } from "../ui";

interface Props {
  extract: (file: File) => Promise<ExtractResponse>;
  onExtracted: (result: ExtractResponse, file: File) => void;
  onCancel: () => void;
}

export default function PlanUploadScreen({ extract, onExtracted, onCancel }: Props) {
  const inputId = useId();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setError(null);
    setBusy(true);
    try {
      onExtracted(await extract(file), file);
    } catch (err) {
      setError(err instanceof Error ? err.message : "We couldn't read this diet plan.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Screen
      title="Upload a diet plan"
      back={{ label: "Cancel", onClick: onCancel }}
      subtitle="Choose the PDF your nutritionist gave you. We'll read its meals, targets and restrictions for you to check before anything is saved."
    >
      {busy ? (
        <Loading>Reading your plan… this can take up to 20 seconds.</Loading>
      ) : (
        <div className="stack">
          {error && <Notice tone="error">{error}</Notice>}
          <UploadTarget
            htmlFor={inputId}
            icon="document"
            title={error ? "Try another file" : "Choose your diet plan (PDF)"}
            hint="Nothing is saved until you confirm it"
          />
          <input
            id={inputId}
            type="file"
            accept="application/pdf"
            className="visually-hidden"
            onChange={handleChange}
          />
        </div>
      )}
    </Screen>
  );
}
