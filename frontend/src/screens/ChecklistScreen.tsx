/** Today's checklist (FR-24; specs/NUTRI-14.md AC-10). Each slot is one big tap target; the
 * rendered state is always what the API returned, so a failed save never looks like a success. */
import { useCallback, useEffect, useState } from "react";
import { ApiError, isoDate, type ChecklistOut } from "../api/client";
import { EmptyState, Loading, Notice, ProgressBar, Screen, Text, ToggleRow } from "../ui";

interface Props {
  load: (date: string) => Promise<ChecklistOut>;
  setSlot: (date: string, slotId: string, done: boolean) => Promise<ChecklistOut>;
  date?: string;
  onBack?: () => void;
}

export default function ChecklistScreen({ load, setSlot, date, onBack }: Props) {
  const day = date ?? isoDate();
  const [checklist, setChecklist] = useState<ChecklistOut | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    load(day)
      .then((result) => {
        if (!cancelled) setChecklist(result);
      })
      .catch((failure: unknown) => {
        if (cancelled) return;
        // A 404 is the ordinary "you have no plan yet" case, not a failure to report as one.
        setNotice(
          failure instanceof ApiError
            ? failure.message
            : "We couldn't load your checklist just now.",
        );
      });
    return () => {
      cancelled = true;
    };
  }, [load, day]);

  const toggle = useCallback(
    async (slotId: string, done: boolean) => {
      setError(null);
      setBusy(slotId);
      try {
        setChecklist(await setSlot(day, slotId, done));
      } catch (failure: unknown) {
        setError(
          failure instanceof ApiError
            ? failure.message
            : "We couldn't save that tap. Please try again.",
        );
      } finally {
        setBusy(null);
      }
    },
    [setSlot, day],
  );

  const done = checklist?.slots.filter((slot) => slot.done).length ?? 0;

  return (
    <Screen title="Today's checklist" back={onBack && { label: "Back", onClick: onBack }}>
      <div className="stack">
        {!checklist && !notice && <Loading>Loading your checklist…</Loading>}
        {notice && <EmptyState icon="list" title="No checklist today" message={notice} />}
        {error && <Notice tone="error">{error}</Notice>}
        {checklist && (
          <>
            <div className="stack" data-gap="sm">
              <Text variant="secondary">
                {done} of {checklist.slots.length} done
              </Text>
              <ProgressBar label="Checklist progress" value={done} max={checklist.slots.length} />
            </div>
            <ul className="stack" data-gap="sm">
              {checklist.slots.map((slot) => (
                <li key={slot.id}>
                  <ToggleRow
                    pressed={slot.done}
                    disabled={busy === slot.id}
                    onToggle={() => toggle(slot.id, !slot.done)}
                    title={`${slot.name}${slot.time_hint ? ` · ${slot.time_hint}` : ""}`}
                    detail={slot.items.length > 0 ? slot.items.join(", ") : undefined}
                  />
                </li>
              ))}
            </ul>
          </>
        )}
      </div>
    </Screen>
  );
}
