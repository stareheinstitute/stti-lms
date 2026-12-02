// The demo banner is Enterprise Edition only: it resolves to an ee-stub that
// renders nothing, and every module these layouts import from EE has a stub.

import { describe, expect, test } from "bun:test";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";

const WEB = join(import.meta.dir, "..");

const IMPORTS = {
  "app/orgs/[orgslug]/layout.tsx": "components/DemoInstance/DemoInstanceBar",
  "app/auth/layout.tsx": "components/DemoInstance/DemoInstanceBar",
};

describe("demo instances in the OSS build", () => {
  test("every EE module the routes import has a stub", () => {
    for (const [route, mod] of Object.entries(IMPORTS)) {
      expect(readFileSync(join(WEB, route), "utf8")).toContain(`@ee/${mod}`);
      expect(existsSync(join(WEB, "ee-stub", `${mod}.tsx`))).toBe(true);
    }
  });

  test("the banner stub renders nothing", async () => {
    const { default: Bar } = await import("../ee-stub/components/DemoInstance/DemoInstanceBar.tsx");
    expect(Bar()).toBeNull();
  });
});
