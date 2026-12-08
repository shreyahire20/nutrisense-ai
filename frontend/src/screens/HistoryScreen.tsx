/** Searchable meal history (FR-27; specs/NUTRI-14.md AC-10). One date picker, one list. */
import { useEffect, useState } from "react";
import { isoDate, type MealHistoryOut } from "../api/client";
import { EmptyState, Field, ListGroup, ListRow, Loading, Notice, Screen } from "../ui";

interface Props {
  load: (date: string) => Promise<MealHistoryOut>;
  onBack?: () => void;
}

function timeOf(iso: string): string {
  return new Date(iso).toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit",
  });
}

export default function HistoryScreen({ load, onBack }: Props) {
  const [date, setDate] = useState(isoDate());
  const [history, setHistory] = useState<MealHistoryOut | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    // An incomplete date typed into the picker is not worth a request.
    if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) return;
    let cancelled = false;
    load(date)
      .then((result) => {
        if (!cancelled) {
          setHistory(result);
          setError(null);
        }
      })
      .catch(() => {
        if (!cancelled) setError("We couldn't load your history just now.");
      });
    return () => {
      cancelled = true;
    };
  }, [load, date]);

  return (
    <Screen title="Meal history" back={onBack && { label: "Back", onClick: onBack }}>
      <div className="stack">
        <Field
          label="Show meals from"
          type="date"
          value={date}
          onChange={(event) => setDate(event.target.value)}
        />
        {error && <Notice tone="error">{error}</Notice>}
        {!history && !error && <Loading>Loading your meals…</Loading>}
        {history && history.meals.length === 0 && (
          <EmptyState icon="clock" title="Nothing here" message="No meals logged that day." />
        )}
        {history && history.meals.length > 0 && (
          <ListGroup header={`${history.meals.length} ${history.meals.length === 1 ? "meal" : "meals"}`}>
            {history.meals.map((meal) => (
              <ListRow
                key={meal.id}
                title={timeOf(meal.logged_at)}
                detail={meal.items.map((item) => item.label).join(", ")}
                trailing={
                  meal.total_nutrition ? `${Math.round(meal.total_nutrition.calories)} kcal` : undefined
                }
              />
            ))}
          </ListGroup>
        )}
      </div>
    </Screen>
  );
}
