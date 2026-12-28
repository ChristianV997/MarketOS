// The command centre's type scale and fonts: classes survive cn(), and no page calls a font service.
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";

import { importSrc } from "./helpers/load-ts.mjs";

const read = (path) => readFile(new URL(`../${path}`, import.meta.url), "utf8");
const { cn } = await importSrc("lib/utils");
const { default: tailwind } = await import("../tailwind.config.js");

test("cn() keeps every custom font size beside a text colour", () => {
  for (const size of Object.keys(tailwind.theme.extend.fontSize)) {
    assert.equal(cn(`text-${size}`, "text-on-surface"), `text-${size} text-on-surface`);
    assert.equal(cn("text-xs", `text-${size}`), `text-${size}`);
  }
  assert.equal(cn("text-red-400", "text-on-surface"), "text-on-surface");
});

test("fonts are served by the app, from exactly pinned packages", async () => {
  assert.doesNotMatch(await read("index.html"), /googleapis|gstatic/);
  const css = await read("src/fonts.css");
  const { dependencies } = JSON.parse(await read("package.json"));
  for (const [font, weights] of [["commissioner", [400, 600]], ["red-hat-display", [600, 700]], ["red-hat-mono", [500, 600]]]) {
    assert.match(dependencies[`@fontsource/${font}`] ?? "", /^\d+\.\d+\.\d+$/);
    for (const weight of weights) assert.ok(css.includes(`@fontsource/${font}/${weight}.css`), `${font} ${weight}`);
  }
});

test("the mobile header is as tall as the drawer's top offset", async () => {
  const [shell, sidebar] = await Promise.all([read("src/components/layout/Shell.tsx"), read("src/components/layout/Sidebar.tsx")]);
  const header = shell.match(/<header className="([^"]+)"/)[1].split(" ");
  const offset = sidebar.match(/max-md:top-(\d+)/)[1];
  assert.ok(header.includes(`h-${offset}`), header.join(" "));
});

test("the shell and dashboard describe the runtime as supervised", async () => {
  for (const path of ["src/components/layout/Shell.tsx", "src/components/layout/Sidebar.tsx", "src/pages/Dashboard.tsx"]) {
    assert.doesNotMatch(await read(path), /autonomous/i, path);
  }
});
