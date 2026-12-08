/**
 * Upload → review → logged (FR-05–FR-11). Holds the analysis in memory only; the API writes
 * the meal on confirm alone (NFR-04).
 */
import { useEffect, useState, type ReactNode } from "react";
import { analyzeMealPhoto, confirmMeal, type AnalyzeResponse, type MealLogOut } from "../api/client";
import LoggedScreen from "../screens/LoggedScreen";
import ReviewScreen from "../screens/ReviewScreen";
import UploadScreen from "../screens/UploadScreen";
import { NavDirectionProvider, type NavDirection } from "../ui";

interface Props {
  onExit: () => void;
}

type Step =
  | { kind: "upload" }
  | { kind: "review"; analysis: AnalyzeResponse; previewUrl: string | null }
  | { kind: "logged"; meal: MealLogOut };

function previewOf(file: File): string | null {
  return typeof URL.createObjectURL === "function" ? URL.createObjectURL(file) : null;
}

export default function MealPhotoFlow({ onExit }: Props) {
  const [step, setStepState] = useState<Step>({ kind: "upload" });
  // The flow is entered by a push from home; going back to the upload step is a pop.
  const [direction, setDirection] = useState<NavDirection>("push");
  const setStep = (next: Step, towards: NavDirection = "push") => {
    setDirection(towards);
    setStepState(next);
  };
  const previewUrl = step.kind === "review" ? step.previewUrl : null;

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  const nav = (screen: ReactNode) => (
    <NavDirectionProvider value={direction}>{screen}</NavDirectionProvider>
  );

  if (step.kind === "review") {
    return nav(
      <ReviewScreen
        analysis={step.analysis}
        previewUrl={step.previewUrl}
        confirm={confirmMeal}
        onConfirmed={(meal) => setStep({ kind: "logged", meal })}
        onRetake={() => setStep({ kind: "upload" }, "pop")}
      />
    );
  }
  if (step.kind === "logged") {
    return nav(
      <LoggedScreen
        meal={step.meal}
        onLogAnother={() => setStep({ kind: "upload" })}
        onDone={onExit}
      />
    );
  }
  return nav(
    <UploadScreen
      analyze={analyzeMealPhoto}
      onAnalyzed={(analysis, file) =>
        setStep({ kind: "review", analysis, previewUrl: previewOf(file) })
      }
      onCancel={onExit}
    />
  );
}
