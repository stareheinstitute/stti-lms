// Behaviour tests for the feature-gate reason resolver, plus a static guard on
// the one surface that hosts the toggle for the feature it is gated by.
//
// A gate that hides the switch controlling its own feature is a one-way door:
// turning the feature off replaces the page with the disabled card, and the
// switch that would turn it back on never mounts again. On self-hosted there is
// no other way out, so the escape hatch below is load-bearing.

import { describe, expect, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";

import { resolveGateReason } from "../lib/features/gateReason.ts";

describe("resolveGateReason: switched-off features", () => {
  test("blocks with the disabled reason by default and says who switched it off", () => {
    const result = resolveGateReason({
      resolved: { enabled: false, available: true, disabled_by: "org" },
      shipped: true,
      orgLoaded: true,
    });

    expect(result.reason).toBe("disabled");
    expect(result.disabledBy).toBe("org");
    expect(result.enabled).toBe(false);
  });

  test("lets the surface that hosts the switch through when it opts in", () => {
    const result = resolveGateReason({
      resolved: { enabled: false },
      shipped: true,
      orgLoaded: true,
      allowWhenDisabled: true,
    });

    expect(result.reason).toBeUndefined();
    // The hatch suppresses the gate, not the truth: the host still needs to
    // know the feature is off so it can say so above the switch.
    expect(result.enabled).toBe(false);
  });
});

describe("resolveGateReason: unavailable features", () => {
  test("the opt-out never unlocks a feature this installation does not offer", () => {
    const result = resolveGateReason({
      resolved: { enabled: false, available: false },
      shipped: true,
      orgLoaded: true,
      allowWhenDisabled: true,
    });

    expect(result.reason).toBe("unavailable");
  });

  test("a feature the app does not ship is unavailable when the API says nothing", () => {
    const result = resolveGateReason({ resolved: undefined, shipped: false, orgLoaded: true });

    expect(result.reason).toBe("unavailable");
  });

  test("a shipped feature the API never resolved is granted", () => {
    const result = resolveGateReason({ resolved: undefined, shipped: true, orgLoaded: true });

    expect(result.enabled).toBe(true);
    expect(result.reason).toBeUndefined();
  });

  test("decides nothing while the organization is still loading", () => {
    const result = resolveGateReason({ resolved: undefined, shipped: false, orgLoaded: false });

    expect(result.loading).toBe(true);
    expect(result.reason).toBeUndefined();
  });
});

describe("Organization AI settings page", () => {
  const webRoot = path.resolve(import.meta.dirname, "..");
  const src = fs.readFileSync(
    path.join(webRoot, "components/Dashboard/Pages/Org/OrgEditAI/OrgEditAI.tsx"),
    "utf8"
  );

  // Attribute order and line breaks are free to change; the prop is not.
  const gates = [...src.matchAll(/<FeatureGate\b([^>]*)>/g)].map((m) => m[1]);
  const aiGates = gates.filter((attrs) => /feature=\{?\s*['"]ai['"]\s*\}?/.test(attrs));

  test("the page still hosts the AI toggle", () => {
    // Keeps the guard below honest: if the switch ever moves off this page the
    // gate assertion would pass vacuously.
    expect(src).toContain("ai.enable_ai");
  });

  test("any gate on the ai feature opts out of the disabled branch", () => {
    for (const attrs of aiGates) {
      expect(attrs).toMatch(/\ballowWhenDisabled\b/);
      expect(attrs).not.toMatch(/allowWhenDisabled=\{\s*false\s*\}/);
    }
  });
});

describe("FeatureGate", () => {
  const webRoot = path.resolve(import.meta.dirname, "..");
  const src = fs.readFileSync(
    path.join(webRoot, "components/Dashboard/Shared/FeatureGate/FeatureGate.tsx"),
    "utf8"
  );

  test("declares the opt-out prop", () => {
    expect(src).toMatch(/allowWhenDisabled\??\s*:\s*boolean/);
  });

  // The resolver tests above cannot see this wiring. If the gate stopped
  // handing the prop to the hook, every opted-in page would lock its admins
  // out again while the rest of the suite stayed green.
  test("forwards the opt-out into the resolved-feature hook", () => {
    const call = src.match(/useResolvedFeature\(([^)]*)\)/);
    expect(call).not.toBeNull();
    expect(call[1]).toMatch(/\ballowWhenDisabled\b/);
  });
});
