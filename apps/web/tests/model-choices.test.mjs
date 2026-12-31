import { describe, expect, test } from "bun:test";

import { MAX_FALLBACKS, addFallback, isFreeModel, parseLimit, toggleFallback } from "../lib/ai/modelChoices.ts";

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

describe("backup models", () => {
  test("a backup is added at the end, never the main model, never twice", () => {
    const withOne = addFallback([], "gpt-4o", "gpt-4o-mini");

    expect(withOne).toEqual(["gpt-4o-mini"]);
    expect(addFallback(withOne, "gpt-4o", "gpt-4o")).toEqual(["gpt-4o-mini"]);
    expect(addFallback(withOne, "gpt-4o", "gpt-4o-mini")).toEqual(["gpt-4o-mini"]);
    expect(addFallback(withOne, "gpt-4o", "  ")).toEqual(["gpt-4o-mini"]);
  });

  test("the list stops growing at the maximum", () => {
    const full = Array.from({ length: MAX_FALLBACKS }, (_, i) => `m${i}`);

    expect(addFallback(full, null, "extra")).toEqual(full);
  });
});

describe("free models", () => {
  test("only OpenRouter's :free slugs and its free router use the free-call limits", () => {
    expect(isFreeModel("vendor/chat:free")).toBe(true);
    expect(isFreeModel("openrouter/free")).toBe(true);
    expect(isFreeModel("gpt-4o-mini")).toBe(false);
  });
});
