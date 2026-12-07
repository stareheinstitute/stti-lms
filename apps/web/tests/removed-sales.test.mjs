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

test("no plan screen, plan badge or upgrade prompt remains on the website", () => {
  const removed = [
    "services/plans", "services/packs", "services/orgs/planOverview.ts", "components/Dashboard/Shared/PlanRestricted",
    "components/Hooks/usePlan.ts", "components/Hooks/useOrgTrial.ts", "components/Hooks/useEnterprisePlan.tsx",
  ];
  const mentions = sourceFiles.filter((file) =>
    /services\/(plans\/|packs\/)|PlanRestricted|PlanBadge|UpgradeModal|usePlan\b|getUpgradeUrl|planMeetsRequirement|requiresPlan/.test(
      readFileSync(join(webRoot, file), "utf8"),
    ),
  );

  expect(removed.filter((path) => existsSync(join(webRoot, path)) && sourceFiles.some((file) => file.startsWith(path)))).toEqual([]);
  expect(mentions).toEqual([]);
});

test("every feature the website treats as unshipped is unshipped in the API too", () => {
  const keys = (source) => [...source.matchAll(/'([a-z_0-9]+)'/g)].map((match) => match[1]);
  const web = readFileSync(join(webRoot, "services/features/availability.ts"), "utf8");
  const api = readFileSync(join(webRoot, "../api/src/core/deployment_mode.py"), "utf8");
  const webKeys = keys(web.slice(web.indexOf("new Set(["), web.indexOf("])")));
  const apiBlock = api.slice(api.indexOf("UNAVAILABLE_FEATURES: frozenset"));
  const apiKeys = keys(apiBlock.slice(0, apiBlock.indexOf("})")));

  expect(webKeys.length).toBeGreaterThan(0);
  expect(webKeys.filter((key) => !apiKeys.includes(key))).toEqual([]);
});

test("no screen counts a seat, a plan limit or a gated page capability", () => {
  const mentions = sourceFiles.filter((file) =>
    /occupies_seat|isMemberLimitError|useOrgUsage|services\/orgs\/usage|plan_allowed|invitesGate|recommendedPlan|LandingCaps|plan_limit/.test(
      readFileSync(join(webRoot, file), "utf8"),
    ),
  );
  const english = JSON.parse(readFileSync(join(webRoot, "locales/en.json"), "utf8"));

  expect(mentions).toEqual([]);
  expect(english.notifications.categories.plan).toBeUndefined();
});

test("no screen or request path chooses an organisation or a hosting mode", () => {
  const removed = [
    "services/custom_domains/custom_domains.ts", "components/Dashboard/Pages/Org/OrgEditDomains/OrgEditDomains.tsx",
    "lib/saas.ts", "lib/eeGate.ts", "lib/orgScripts.ts",
  ];
  const mentions = sourceFiles.filter((file) =>
    /getTenancy|isMultiOrgModeEnabled|LH_tenancy|x-lh-tenancy|LH_custom_domain|x-sttihub-client-host|isSaaSMode|dash\/developers\/domains/.test(
      readFileSync(join(webRoot, file), "utf8"),
    ),
  );

  expect(removed.filter((path) => existsSync(join(webRoot, path)))).toEqual([]);
  expect(mentions).toEqual([]);
});

test("the proxy serves the institute whatever host the request names", async () => {
  const realFetch = globalThis.fetch;
  globalThis.fetch = async () =>
    new Response(
      JSON.stringify({ default_org_slug: "default", frontend_domain: "institute.test", top_domain: "institute.test" }),
      { status: 200, headers: { "content-type": "application/json" } },
    );
  try {
    const { NextRequest } = await import("next/server");
    const { default: proxy } = await import("../proxy.ts");
    const res = await proxy(new NextRequest("https://other.institute.test/courses", { headers: { host: "other.institute.test" } }));

    expect(res.headers.get("x-middleware-rewrite")).toBe("https://other.institute.test/orgs/default/courses");
    expect(res.headers.get("set-cookie")).not.toContain("Domain=");
  } finally {
    globalThis.fetch = realFetch;
  }
});
