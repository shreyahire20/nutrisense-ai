/** AC-6 (specs/NUTRI-18.md): every text/background pairing meets WCAG AA in both themes.
 *
 * The pairs are the ones the component styles actually use; adding a new pairing to
 * components.css means adding it here too. */
import tokensCss from "./tokens.css?raw";
import { contrastRatio, parseTokens } from "./contrast";

/** [foreground, background, minimum ratio]. 4.5 for text, 3 for UI boundaries (WCAG 1.4.11). */
const PAIRS: [string, string, number][] = [
  ["label", "bg", 4.5],
  ["label", "surface", 4.5],
  ["label", "fill", 4.5],
  ["label-secondary", "bg", 4.5],
  ["label-secondary", "surface", 4.5],
  ["label-secondary", "fill", 4.5],
  ["placeholder", "surface", 4.5],
  ["accent-text", "bg", 4.5],
  ["accent-text", "surface", 4.5],
  ["accent-text", "accent-tint", 4.5],
  ["label", "accent-tint", 4.5],
  ["label-secondary", "accent-tint", 4.5],
  ["on-accent", "accent-fill", 4.5],
  ["destructive", "bg", 4.5],
  ["destructive", "surface", 4.5],
  ["high-text", "high-bg", 4.5],
  ["medium-text", "medium-bg", 4.5],
  ["low-text", "low-bg", 4.5],
  ["user-text", "user-bg", 4.5],
  ["bg", "label", 4.5],
  ["field-border", "surface", 3],
  ["accent-fill", "surface", 3],
  ["accent-fill", "fill", 3],
  ["focus", "bg", 3],
  ["focus", "surface", 3],
];

const themes = parseTokens(tokensCss);

test("contrastRatio matches the WCAG reference values", () => {
  expect(contrastRatio("#000000", "#ffffff")).toBeCloseTo(21, 1);
  expect(contrastRatio("#777777", "#ffffff")).toBeCloseTo(4.48, 2);
  expect(contrastRatio("#fff", "#fff")).toBeCloseTo(1, 5);
});

test("parseTokens reads the light theme and merges dark overrides", () => {
  const css = ":root { --color-a: #111111; --color-b: #eeeeee; }\n" +
    "@media (prefers-color-scheme: dark) { :root { --color-a: #fafafa; } }";
  const parsed = parseTokens(css);
  expect(parsed.light).toEqual({ a: "#111111", b: "#eeeeee" });
  expect(parsed.dark).toEqual({ a: "#fafafa", b: "#eeeeee" });
});

describe.each(["light", "dark"] as const)("AC-6: %s theme", (theme) => {
  test.each(PAIRS)("%s on %s ≥ %d:1", (fg, bg, minimum) => {
    const colours = themes[theme];
    expect(colours[fg], `--color-${fg} missing`).toBeDefined();
    expect(colours[bg], `--color-${bg} missing`).toBeDefined();
    expect(contrastRatio(colours[fg], colours[bg])).toBeGreaterThanOrEqual(minimum);
  });
});
