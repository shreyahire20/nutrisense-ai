/** AC-1 (specs/NUTRI-18.md): colours are defined once, in tokens.css, and nowhere else.
 *
 * The .item-on / .seg defects came from styles that hard-coded their own colours and were then
 * reused where those colours did not work. With every colour a named token, a component can
 * only say *what* a colour is for, and the token decides what it looks like in each theme. */
import tokensCss from "./tokens.css?raw";

const COLOUR_LITERAL = /#[0-9a-fA-F]{3,8}\b|\b(?:rgba?|hsla?)\(/;

const sources = {
  ...import.meta.glob("../**/*.tsx", { query: "?raw", import: "default", eager: true }),
  ...import.meta.glob("../**/*.css", { query: "?raw", import: "default", eager: true }),
} as Record<string, string>;

function literalsIn(source: string): string[] {
  return source
    .split("\n")
    .map((line, index) => ({ line: line.trim(), number: index + 1 }))
    .filter(({ line }) => COLOUR_LITERAL.test(line))
    .map(({ line, number }) => `${number}: ${line}`);
}

test("AC-1: tokens.css defines the colour tokens", () => {
  expect(tokensCss).toMatch(/--color-label:\s*#/);
  expect(tokensCss).toMatch(/--color-accent-fill:\s*#/);
});

test("AC-1: no colour literal outside tokens.css", () => {
  const offenders = Object.entries(sources)
    // Keys are relative to this directory, so tokens.css is "./tokens.css".
    .filter(([file]) => file !== "./tokens.css")
    .flatMap(([file, source]) => literalsIn(source).map((hit) => `${file}:${hit}`));
  expect(offenders).toEqual([]);
});
