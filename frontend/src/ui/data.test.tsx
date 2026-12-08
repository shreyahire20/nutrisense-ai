/** Data-display primitives for the dashboard, logged meal and checklist (specs/NUTRI-18.md;
 * FR-28). Charts follow the dataviz method: the numbers are always present as text, series
 * identity never rests on colour alone, and the chart is decoration over a readable list. */
import { render, screen, within } from "@testing-library/react";
import { MacroBar, ProgressBar, StatValue, WeekChart } from ".";

test("StatValue shows the figure, its unit and a label", () => {
  render(<StatValue value={930} unit="kcal" label="Today" />);
  expect(screen.getByText("930")).toBeInTheDocument();
  expect(screen.getByText("kcal")).toBeInTheDocument();
  expect(screen.getByText("Today")).toBeInTheDocument();
});

describe("MacroBar", () => {
  const totals = { calories: 930, protein_g: 53.5, carbs_g: 103.5, fat_g: 29.5 };

  test("each macro is labelled in text with grams and energy share", () => {
    render(<MacroBar nutrition={totals} />);
    // protein 214 kcal, carbs 414, fat 265.5 -> 24%, 46%, 30%
    expect(screen.getByText("53.5 g")).toBeInTheDocument();
    expect(screen.getByText("Protein")).toBeInTheDocument();
    expect(screen.getByText("24%")).toBeInTheDocument();
    expect(screen.getByText("46%")).toBeInTheDocument();
    expect(screen.getByText("30%")).toBeInTheDocument();
  });

  test("the bar is one image with a spoken summary; segments are sized by energy share", () => {
    const { container } = render(<MacroBar nutrition={totals} />);
    const bar = screen.getByRole("img", { name: /energy from protein 24%, carbs 46%, fat 30%/i });
    const segments = bar.querySelectorAll("[data-macro]");
    expect(segments).toHaveLength(3);
    expect((segments[1] as HTMLElement).style.flexGrow).toBe("414");
    expect(container.querySelectorAll("li")).toHaveLength(0);
  });

  test("a macro with no energy draws no segment (no sliver for 0 g)", () => {
    const { container } = render(
      <MacroBar nutrition={{ calories: 165, protein_g: 31, carbs_g: 0, fat_g: 3.6 }} />,
    );
    const drawn = Array.from(container.querySelectorAll("div.macro-bar [data-macro]")).map((el) =>
      el.getAttribute("data-macro"),
    );
    expect(drawn).toEqual(["protein", "fat"]);
    expect(screen.getByText("0 g")).toBeInTheDocument();
  });

  test("an empty meal shows an empty track, not NaN", () => {
    render(<MacroBar nutrition={{ calories: 0, protein_g: 0, carbs_g: 0, fat_g: 0 }} />);
    expect(screen.getAllByText("0%")).toHaveLength(3);
    expect(screen.queryByText(/nan/i)).toBeNull();
  });
});

describe("WeekChart", () => {
  const days = [
    { date: "2026-09-21", calories: 1250 },
    { date: "2026-09-22", calories: 0 },
    { date: "2026-09-23", calories: 625 },
  ];

  test("is hidden from assistive tech – the daily list is the accessible table", () => {
    const { container } = render(<WeekChart days={days} today="2026-09-23" />);
    const chart = container.firstElementChild as HTMLElement;
    expect(chart).toHaveAttribute("aria-hidden", "true");
    expect(container.querySelectorAll("li")).toHaveLength(0);
  });

  test("bars are scaled to the week's maximum and today is marked", () => {
    const { container } = render(<WeekChart days={days} today="2026-09-23" />);
    const bars = container.querySelectorAll<HTMLElement>("[data-bar]");
    expect(bars).toHaveLength(3);
    expect(bars[0].style.getPropertyValue("--fill")).toBe("1");
    expect(bars[1].style.getPropertyValue("--fill")).toBe("0");
    expect(bars[2].style.getPropertyValue("--fill")).toBe("0.5");
    expect(bars[2].closest("[data-today]")).not.toBeNull();
  });

  test("only the peak day is labelled directly (selective labels)", () => {
    const { container } = render(<WeekChart days={days} today="2026-09-23" />);
    const peaks = container.querySelectorAll("[data-peak]");
    expect(peaks).toHaveLength(1);
    expect(within(peaks[0] as HTMLElement).getByText("1250 kcal")).toBeInTheDocument();
  });

  test("an empty week labels no peak", () => {
    const { container } = render(
      <WeekChart days={[{ date: "2026-09-21", calories: 0 }]} today="2026-09-21" />,
    );
    expect(container.querySelectorAll("[data-peak]")).toHaveLength(0);
  });

  test("each bar carries its value for the hover tooltip", () => {
    const { container } = render(<WeekChart days={days} today="2026-09-23" />);
    const first = container.querySelector("[data-bar]")?.closest("div") as HTMLElement;
    expect(within(first).getByText("1250 kcal")).toBeInTheDocument();
  });
});

test("ProgressBar is a labelled progressbar", () => {
  render(<ProgressBar label="Checklist progress" value={2} max={4} />);
  const bar = screen.getByRole("progressbar", { name: "Checklist progress" });
  expect(bar).toHaveAttribute("aria-valuenow", "2");
  expect(bar).toHaveAttribute("aria-valuemax", "4");
});
