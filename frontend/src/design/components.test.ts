/** AC-2 (specs/NUTRI-18.md): every component style states which element it is for.
 *
 * `.item-on` was written for a list item and reused on a button; `.seg` was written for a label
 * and reused on a button. A selector like `button.btn` cannot silently apply to a <label>, so the
 * element a style was designed for is part of the style itself. Screens then reach component
 * styles only through the primitives in ../ui, never by class name. */
import componentsCss from "./components.css?raw";

const screenSources = {
  ...import.meta.glob("../screens/*.tsx", { query: "?raw", import: "default", eager: true }),
  ...import.meta.glob("../quicktap/*.tsx", { query: "?raw", import: "default", eager: true }),
  ...import.meta.glob("../meal/*.tsx", { query: "?raw", import: "default", eager: true }),
  ...import.meta.glob("../plan/*.tsx", { query: "?raw", import: "default", eager: true }),
  ...import.meta.glob("../App.tsx", { query: "?raw", import: "default", eager: true }),
} as Record<string, string>;

/** Every selector in the file, with comments and at-rule preludes removed. */
function selectors(css: string): string[] {
  const withoutComments = css.replace(/\/\*[\s\S]*?\*\//g, "");
  const preludes = [...withoutComments.matchAll(/([^{}]+)\{/g)].map((m) => m[1].trim());
  return preludes
    .filter((prelude) => !prelude.startsWith("@") && !/^(from|to|\d+%)$/.test(prelude))
    .flatMap((prelude) => prelude.split(",").map((s) => s.trim()))
    .filter(Boolean);
}

/** Compound selectors (`button.btn:hover`) that carry a class but no element name. */
function unqualified(selector: string): string[] {
  return selector
    .split(/\s*[>+~]\s*|\s+/)
    .map((compound) => compound.replace(/::?[a-z-]+(\([^)]*\))?/g, ""))
    .filter((compound) => compound.includes(".") && !/^[a-z][a-z0-9]*\./.test(compound));
}

function componentClasses(css: string): string[] {
  const names = new Set<string>();
  for (const selector of selectors(css)) {
    for (const match of selector.matchAll(/\.([a-z][a-z0-9-]*)/g)) names.add(match[1]);
  }
  return [...names];
}

test("AC-2: components.css has component styles to check", () => {
  expect(componentClasses(componentsCss).length).toBeGreaterThan(10);
});

test("AC-2: every class in a component selector is qualified by its element", () => {
  const offenders = selectors(componentsCss).filter((selector) => unqualified(selector).length > 0);
  expect(offenders).toEqual([]);
});

test("AC-2: every component block is documented with the element it is for", () => {
  // Each block opens with a comment of the form `/* <Name> – <element> ... */`.
  const blocks = componentsCss.split(/\n(?=\/\* [A-Z][A-Za-z]+ – <)/).slice(1);
  expect(blocks.length).toBeGreaterThan(5);
  const covered = new Set(blocks.flatMap((block) => componentClasses(block)));
  const undocumented = componentClasses(componentsCss).filter((name) => !covered.has(name));
  expect(undocumented).toEqual([]);
});

test("AC-2: screens use primitives, not component class names", () => {
  const classes = componentClasses(componentsCss);
  const offenders = Object.entries(screenSources).flatMap(([file, source]) =>
    [...source.matchAll(/className=["{`]([^"}`]*)/g)]
      .flatMap((match) => match[1].split(/\s+/))
      .filter((name) => classes.includes(name))
      .map((name) => `${file}: ${name}`),
  );
  expect(offenders).toEqual([]);
});
