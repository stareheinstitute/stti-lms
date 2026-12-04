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
