import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";

import { importSrc } from "./helpers/load-ts.mjs";

test("launch, scale and kill run only after a yes, and name what they act on", async () => {
  const { confirmCampaignAction } = await importSrc("lib/confirmCampaignAction.ts");
  for (const action of ["launch", "scale", "kill"]) {
    const asked = [];
    let ran = 0;
    confirmCampaignAction(action, "camp_nz_009", () => ran++, (question) => { asked.push(question); return false; });
    assert.equal(ran, 0, `${action} ran after a no`);
    assert.match(asked[0], /camp_nz_009/);
    confirmCampaignAction(action, "camp_nz_009", () => ran++, () => true);
    assert.equal(ran, 1, `${action} did not run after a yes`);
  }
});

test("pause and hold stay one click", async () => {
  const { confirmCampaignAction } = await importSrc("lib/confirmCampaignAction.ts");
  for (const action of ["pause", "hold"]) {
    let ran = 0;
    confirmCampaignAction(action, "camp", () => ran++, () => assert.fail(`${action} asked`));
    assert.equal(ran, 1);
  }
});

test("the campaigns screen sends both controls through the confirm step", async () => {
  const page = await readFile(new URL("../src/pages/Campaigns.tsx", import.meta.url), "utf8");
  assert.match(page, /confirmCampaignAction\("launch", launchProduct\.trim\(\), \(\) => tikTokLaunch\.mutate\(/);
  assert.match(page, /confirmCampaignAction\(action, id, \(\) => override\.mutate\(\{ id, action \}\)\)/);
  assert.equal(page.match(/\.mutate\(/g).length, 2);
});
