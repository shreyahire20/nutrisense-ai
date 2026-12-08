/** Data display: hero figures, the macro energy split, the week's bars and progress
 * (specs/NUTRI-18.md; FR-28). Following the dataviz method:
 *  - the job picks the form: one headline number is a StatValue, not a chart;
 *  - the three macros are categorical, in a fixed order validated for colour-vision
 *    deficiency (tokens --color-protein / -carbs / -fat), and each is also named in text;
 *  - the week is one series, so it has no legend, and the list beside it is its table view. */
import type { CSSProperties, ReactNode } from "react";
import type { Nutrition } from "../api/client";

export function StatValue({ value, unit, label }: { value: ReactNode; unit: string; label?: ReactNode }) {
  return (
    <div className="stat">
      {label && <span className="stat-label">{label}</span>}
      <span className="stat-figure">
        <span className="stat-value">{value}</span> <span className="stat-unit">{unit}</span>
      </span>
    </div>
  );
}

const MACROS = [
  { key: "protein", name: "Protein", grams: (n: Nutrition) => n.protein_g, kcalPerGram: 4 },
  { key: "carbs", name: "Carbs", grams: (n: Nutrition) => n.carbs_g, kcalPerGram: 4 },
  { key: "fat", name: "Fat", grams: (n: Nutrition) => n.fat_g, kcalPerGram: 9 },
] as const;

/** Share of energy from each macro – what a stacked bar can show honestly, since grams of fat
 * and grams of carbohydrate are not the same amount of food energy. */
export function MacroBar({ nutrition }: { nutrition: Nutrition }) {
  const energy = MACROS.map((macro) => macro.grams(nutrition) * macro.kcalPerGram);
  const total = energy.reduce((sum, value) => sum + value, 0);
  const shares = energy.map((value) => (total > 0 ? Math.round((value / total) * 100) : 0));
  const summary = `Energy from ${MACROS.map((m, i) => `${m.name.toLowerCase()} ${shares[i]}%`).join(", ")}`;
  return (
    <div className="macro">
      <div className="macro-bar" role="img" aria-label={summary}>
        {MACROS.map((macro, index) =>
          energy[index] > 0 ? (
            <span
              key={macro.key}
              className="macro-segment"
              data-macro={macro.key}
              style={{ flexGrow: energy[index] }}
            />
          ) : null,
        )}
      </div>
      <div className="macro-legend">
        {MACROS.map((macro, index) => (
          <span key={macro.key} className="macro-key" data-macro={macro.key}>
            <span className="macro-swatch" aria-hidden="true" />
            <span className="macro-name">{macro.name}</span>
            <span className="macro-grams">{`${macro.grams(nutrition)} g`}</span>
            <span className="macro-share">{`${shares[index]}%`}</span>
          </span>
        ))}
      </div>
    </div>
  );
}

function weekday(date: string): string {
  return new Date(`${date}T00:00:00`).toLocaleDateString([], { weekday: "narrow" });
}

/** The week's calories as bars. Decorative for assistive tech: the daily list next to it
 * carries the same numbers as text. Hovering a bar shows its value. */
export function WeekChart({ days, today }: { days: { date: string; calories: number }[]; today: string }) {
  const max = Math.max(...days.map((day) => day.calories), 0);
  // Label only the highest day in place; every other value is one hover (or the list) away.
  const peak = max > 0 ? days.find((day) => day.calories === max)?.date : undefined;
  return (
    <div className="week-chart" aria-hidden="true">
      {days.map((day) => {
        const fill = max > 0 ? Number((day.calories / max).toFixed(3)) : 0;
        return (
          <div
            key={day.date}
            className="week-day"
            data-today={day.date === today || undefined}
            data-peak={day.date === peak || undefined}
          >
            <span className="week-tip">{`${Math.round(day.calories)} kcal`}</span>
            <span className="week-track">
              <span className="week-bar" data-bar style={{ "--fill": fill } as CSSProperties} />
            </span>
            <span className="week-label">{weekday(day.date)}</span>
          </div>
        );
      })}
    </div>
  );
}

export function ProgressBar({ label, value, max }: { label: string; value: number; max: number }) {
  const fill = max > 0 ? value / max : 0;
  return (
    <div
      className="progress"
      role="progressbar"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={max}
      aria-valuenow={value}
    >
      <span className="progress-fill" style={{ "--fill": fill } as CSSProperties} />
    </div>
  );
}
