// Guards for the removal of sales features (plan step 00.04). Grows with each
// feature removed.
import { test, expect } from "bun:test";
import { existsSync, readFileSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { join } from "node:path";

const webRoot = join(import.meta.dir, "..");
const sourceFiles = execFileSync("git", ["ls-files", "app", "components", "lib", "services", "proxy.ts"], { cwd: webRoot })
  .toString()
  .split("\n")
  .filter((file) => /\.(ts|tsx|js|mjs)$/.test(file) && existsSync(join(webRoot, file)));

test("the marketing sync is gone from the website", () => {
  const mentions = sourceFiles.filter((file) =>
    /emails\/loops|api\/loops|LOOPS_API_KEY|from ['"]loops['"]/.test(readFileSync(join(webRoot, file), "utf8")),
  );
  const dependencies = JSON.parse(readFileSync(join(webRoot, "package.json"), "utf8")).dependencies;

  expect(mentions).toEqual([]);
  expect(dependencies.loops).toBeUndefined();
});

test("no billing, hub or plan-usage screen remains on the website", () => {
  const removed = [
    "app/(hub)", "app/home", "app/api/billing", "services/billing", "components/Billing",
    "components/Onboarding/PlanPicker.tsx", "components/Dashboard/Pages/Org/OrgEditPlanUsage",
  ];
  const imports = sourceFiles.filter((file) =>
    /\(hub\)\/|services\/billing|api\/billing|from ['"]stripe['"]|OrgEditPlanUsage\/|Onboarding\/PlanPicker/.test(readFileSync(join(webRoot, file), "utf8")),
  );
  const dependencies = JSON.parse(readFileSync(join(webRoot, "package.json"), "utf8")).dependencies;

  expect(removed.filter((path) => existsSync(join(webRoot, path)))).toEqual([]);
  expect(imports).toEqual([]);
  expect(dependencies.stripe).toBeUndefined();
});

test("sign-in paths that used to reach the hub land on the institute's home page", async () => {
  const realFetch = globalThis.fetch;
  globalThis.fetch = async () =>
    new Response(
      JSON.stringify({ tenancy: "single", mode: "oss", default_org_slug: "default", frontend_domain: "institute.test", top_domain: "institute.test" }),
      { status: 200, headers: { "content-type": "application/json" } },
    );
  try {
    const { NextRequest } = await import("next/server");
    const { default: proxy } = await import("../proxy.ts");
    const visit = (path) =>
      proxy(new NextRequest(`https://institute.test${path}`, { headers: { host: "institute.test", cookie: "LH_session=1" } }));

    expect((await visit("/home")).headers.get("location")).toBe("https://institute.test/");
    expect((await visit("/login")).headers.get("location")).toBe("https://institute.test/");
  } finally {
    globalThis.fetch = realFetch;
  }
});
