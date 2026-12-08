/**
 * Upload → review → activated (FR-18–FR-23). Holds the extraction in memory only; the API
 * writes the plan on confirm alone (NFR-04).
 */
import { useEffect, useState, type ReactNode } from "react";
import { confirmDietPlan, extractDietPlan, type DietPlanOut, type ExtractResponse } from "../api/client";
import PlanActivatedScreen from "../screens/PlanActivatedScreen";
import PlanReviewScreen from "../screens/PlanReviewScreen";
import PlanUploadScreen from "../screens/PlanUploadScreen";
import { NavDirectionProvider, type NavDirection } from "../ui";

interface Props {
  onExit: () => void;
}

type Step =
  | { kind: "upload" }
  | { kind: "review"; extraction: ExtractResponse; previewUrl: string | null }
  | { kind: "activated"; plan: DietPlanOut };

function previewOf(file: File): string | null {
  return typeof URL.createObjectURL === "function" ? URL.createObjectURL(file) : null;
}

export default function DietPlanFlow({ onExit }: Props) {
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
      <PlanReviewScreen
        extraction={step.extraction}
        previewUrl={step.previewUrl}
        confirm={confirmDietPlan}
        onConfirmed={(plan) => setStep({ kind: "activated", plan })}
        onBack={() => setStep({ kind: "upload" }, "pop")}
      />
    );
  }
  if (step.kind === "activated") {
    return nav(<PlanActivatedScreen plan={step.plan} onDone={onExit} />);
  }
  return nav(
    <PlanUploadScreen
      extract={extractDietPlan}
      onExtracted={(extraction, file) =>
        setStep({ kind: "review", extraction, previewUrl: previewOf(file) })
      }
      onCancel={onExit}
    />
  );
}
