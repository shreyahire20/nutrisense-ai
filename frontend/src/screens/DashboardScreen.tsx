/** Daily and weekly nutrition summary (FR-28; specs/NUTRI-14.md AC-10).
 *
 * Every number here is a sum the API computed from stored meals, so the dashboard cannot drift
 * from the food-database values behind them (FR-10). */
import { useEffect, useState } from "react";
import { isoDate, type SummaryOut, type SummaryPeriod } from "../api/client";
import {
  Card,
  EmptyState,
  ListGroup,
  ListRow,
  Loading,
  MacroBar,
  Notice,
  Screen,
  SegmentedControl,
  StatValue,
  Text,
  WeekChart,
} from "../ui";

interface Props {
  load: (period: SummaryPeriod, date: string) => Promise<SummaryOut>;
  onBack?: () => void;
}

const PERIODS: { value: SummaryPeriod; label: string }[] = [
  { value: "day", label: "Today" },
  { value: "week", label: "This week" },
];

function shortDate(date: string, options: Intl.DateTimeFormatOptions): string {
  return new Date(`${date}T00:00:00`).toLocaleDateString([], options);
}

function mealCount(summary: SummaryOut): string {
  const meals = `${summary.meal_count} ${summary.meal_count === 1 ? "meal" : "meals"} logged`;
  if (summary.period === "day") return `${meals} today`;
  const range = { day: "numeric", month: "short" } as const;
  return `${meals}, ${shortDate(summary.start, range)} – ${shortDate(summary.end, range)}`;
}

export default function DashboardScreen({ load, onBack }: Props) {
  const [period, setPeriod] = useState<SummaryPeriod>("day");
  const [summary, setSummary] = useState<SummaryOut | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    load(period, isoDate())
      .then((result) => {
        if (!cancelled) {
          setSummary(result);
          setError(null);
        }
      })
      .catch(() => {
        if (!cancelled) setError("We couldn't load your summary just now.");
      });
    return () => {
      cancelled = true;
    };
  }, [load, period]);

  const today = isoDate();
  return (
    <Screen title="Nutrition" back={onBack && { label: "Back", onClick: onBack }}>
      <div className="stack">
        <SegmentedControl label="Period" options={PERIODS} value={period} onChange={setPeriod} />
        {error && <Notice tone="error">{error}</Notice>}
        {!summary && !error && <Loading>Loading your summary…</Loading>}
        {summary && (
          <>
            <Card>
              <div className="stack">
                <StatValue
                  value={Math.round(summary.totals.calories)}
                  unit="kcal"
                  label={period === "day" ? "Today" : "This week"}
                />
                <MacroBar nutrition={summary.totals} />
              </div>
            </Card>
            {summary.meal_count === 0 ? (
              <EmptyState
                icon="chart"
                title="Nothing logged yet"
                message="No meals logged in this period yet. Log a meal and its totals appear here."
              />
            ) : (
              <Text variant="secondary">{mealCount(summary)}</Text>
            )}
            {period === "week" && (
              <>
                <Card>
                  <WeekChart
                    days={summary.days.map((day) => ({ date: day.date, calories: day.totals.calories }))}
                    today={today}
                  />
                </Card>
                <ListGroup header="Daily totals">
                  {summary.days.map((entry) => (
                    <ListRow
                      key={entry.date}
                      title={shortDate(entry.date, { weekday: "long", day: "numeric", month: "short" })}
                      trailing={`${Math.round(entry.totals.calories)} kcal`}
                    />
                  ))}
                </ListGroup>
              </>
            )}
          </>
        )}
      </div>
    </Screen>
  );
}
