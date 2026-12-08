/** WCAG 2.x contrast (specs/NUTRI-18.md AC-6), used by the token test rather than at runtime. */

export interface Themes {
  light: Record<string, string>;
  dark: Record<string, string>;
}

function channel(value: number): number {
  const c = value / 255;
  return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
}

function luminance(hex: string): number {
  let digits = hex.replace("#", "");
  if (digits.length === 3) digits = [...digits].map((d) => d + d).join("");
  const [r, g, b] = [0, 2, 4].map((i) => channel(parseInt(digits.slice(i, i + 2), 16)));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

export function contrastRatio(foreground: string, background: string): number {
  const [light, dark] = [luminance(foreground), luminance(background)].sort((a, b) => b - a);
  return (light + 0.05) / (dark + 0.05);
}

/** `--color-*: #hex` declarations inside the first `{…}` after `start`. */
function colourTokens(css: string, start: number): Record<string, string> {
  const open = css.indexOf("{", css.indexOf(":root", start));
  const body = css.slice(open + 1, css.indexOf("}", open));
  const tokens: Record<string, string> = {};
  for (const match of body.matchAll(/--color-([a-z0-9-]+):\s*(#[0-9a-fA-F]{3,8})/g)) {
    tokens[match[1]] = match[2].toLowerCase();
  }
  return tokens;
}

/** The light theme is the top-level `:root`; dark mode overrides it inside a colour-scheme query. */
export function parseTokens(css: string): Themes {
  const light = colourTokens(css, 0);
  const darkQuery = css.indexOf("prefers-color-scheme: dark");
  const dark = darkQuery === -1 ? {} : colourTokens(css, darkQuery);
  return { light, dark: { ...light, ...dark } };
}
