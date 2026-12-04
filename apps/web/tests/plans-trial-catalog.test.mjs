// The trial constants mirror the API, which owns them
// (apps/api/src/services/plans/trial.py). These fail on drift.
import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";

const API = join(import.meta.dir, "../../api/src");
const trialPy = readFileSync(join(API, "services/plans/trial.py"), "utf8");

describe("trial constants match the API", () => {
  const trialTs = readFileSync(join(import.meta.dir, "../services/plans/trial.ts"), "utf8");
  test("plan and length", () => {
    expect(trialTs).toContain(`TRIAL_PLAN = '${trialPy.match(/TRIAL_PLAN = "(\w+)"/)[1]}'`);
    expect(trialTs).toContain(`TRIAL_DAYS = ${trialPy.match(/TRIAL_DAYS = (\d+)/)[1]}`);
  });
});

describe("trial helpers", async () => {
  const { trialProgress } = await import("../services/plans/trial.ts");
  const { hasFeature, featureCounts } = await import("../services/orgs/planOverview.ts");
  test("progress through the trial", () => {
    const t = { started_at: "2026-11-01T00:00:00Z", ends_at: "2026-11-15T00:00:00Z" };
    expect(trialProgress(t, Date.parse("2026-11-08T00:00:00Z"))).toBe(50);
    expect(trialProgress(t, Date.parse("2026-12-01T00:00:00Z"))).toBe(100);
    expect(trialProgress(t, Date.parse("2026-10-01T00:00:00Z"))).toBe(0);
    expect(trialProgress({ started_at: "x", ends_at: "y" })).toBe(0);
  });
  test("features unlocked by the trial count as had", () => {
    expect(hasFeature({ state: "trial" })).toBe(true);
    expect(featureCounts([{ state: "trial" }, { state: "locked" }]).have).toBe(1);
  });
});
