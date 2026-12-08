/** Quick-tap preference survey (FR-02). Tap-only: chips, no text input (NFR-09, AC-8). */
import { useEffect, useState } from "react";
import type { PreferenceOption, PreferenceOptions, PreferencesRequest } from "../api/client";
import { Button, Chip, Loading, Notice, Screen, Section } from "../ui";

interface Props {
  loadOptions: () => Promise<PreferenceOptions>;
  onSubmit: (payload: PreferencesRequest) => Promise<void>;
}

function toggle(values: string[], value: string): string[] {
  return values.includes(value) ? values.filter((v) => v !== value) : [...values, value];
}

function ChipGroup({
  title,
  options,
  selected,
  onToggle,
}: {
  title: string;
  options: PreferenceOption[];
  selected: string[];
  onToggle: (value: string) => void;
}) {
  return (
    <Section title={title}>
      <div className="cluster">
        {options.map((option) => (
          <Chip
            key={option.value}
            selected={selected.includes(option.value)}
            onClick={() => onToggle(option.value)}
          >
            {option.label}
          </Chip>
        ))}
      </div>
    </Section>
  );
}

export default function OnboardingScreen({ loadOptions, onSubmit }: Props) {
  const [options, setOptions] = useState<PreferenceOptions | null>(null);
  const [restrictions, setRestrictions] = useState<string[]>([]);
  const [goals, setGoals] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let cancelled = false;
    loadOptions()
      .then((loaded) => {
        if (!cancelled) setOptions(loaded);
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(err instanceof Error ? err.message : "Could not load options");
      });
    return () => {
      cancelled = true;
    };
  }, [loadOptions]);

  async function handleContinue() {
    setError(null);
    setBusy(true);
    try {
      await onSubmit({ restrictions, goals });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save your preferences");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Screen
      title="Tell us about you"
      subtitle="Tap everything that applies. You can skip anything."
      actions={
        <Button size="large" block onClick={handleContinue} disabled={busy || !options}>
          Continue
        </Button>
      }
    >
      {options ? (
        <>
          <ChipGroup
            title="Dietary restrictions"
            options={options.restrictions}
            selected={restrictions}
            onToggle={(v) => setRestrictions((prev) => toggle(prev, v))}
          />
          <ChipGroup
            title="Goals"
            options={options.goals}
            selected={goals}
            onToggle={(v) => setGoals((prev) => toggle(prev, v))}
          />
        </>
      ) : (
        !error && <Loading>Loading…</Loading>
      )}

      {error && <Notice tone="error">{error}</Notice>}
    </Screen>
  );
}
