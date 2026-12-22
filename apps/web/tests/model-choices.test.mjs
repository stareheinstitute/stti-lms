import { describe, expect, test } from "bun:test";

import { MAX_FALLBACKS, parseLimit, toggleFallback } from "../lib/ai/modelChoices.ts";

describe("model picker limits", () => {
  test("a limit is a positive whole number, otherwise the default applies", () => {
    expect(parseLimit("40")).toBe(40);
    expect(parseLimit(" 7 ")).toBe(7);
    expect(parseLimit("")).toBeNull();
    expect(parseLimit("0")).toBeNull();
    expect(parseLimit("abc")).toBeNull();
  });
});

describe("fallback order", () => {
  test("models are tried in the order they were ticked, and unticking removes one", () => {
    const afterTwo = toggleFallback(toggleFallback([], "a/one:free"), "b/two:free");

    expect(afterTwo).toEqual(["a/one:free", "b/two:free"]);
    expect(toggleFallback(afterTwo, "a/one:free")).toEqual(["b/two:free"]);
  });

  test("no more than the allowed number of fallbacks can be ticked", () => {
    const full = Array.from({ length: MAX_FALLBACKS }, (_, i) => `m/${i}:free`);

    expect(toggleFallback(full, "extra/model:free")).toEqual(full);
  });
});
