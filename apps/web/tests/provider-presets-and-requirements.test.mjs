import { describe, expect, test } from "bun:test";

import { PROVIDER_PRESETS, parseModelNames } from "../lib/ai/providerPresets.ts";
import { requirementOf } from "../lib/assessment/requirements.ts";

describe("model names typed for a provider", () => {
  test("lines and commas both separate names, and blanks and repeats are dropped", () => {
    expect(parseModelNames("gpt-4o-mini, gpt-4o\n\n gpt-4o-mini ,")).toEqual(["gpt-4o-mini", "gpt-4o"]);
  });
});

describe("provider presets", () => {
  test("every service that is not built in saves as an OpenAI-compatible provider", () => {
    const inferway = PROVIDER_PRESETS.find((p) => p.id === "inferway");

    expect(inferway?.kind).toBe("openai_compatible");
    expect(inferway?.baseUrl).toBe("");
  });
});

describe("the required badge in a lesson", () => {
  const summary = {
    items: [
      { activity_uuid: "activity_quiz", name: "Quiz", kind: "quiz", weight: null, handed_in: false, counts_toward_result: false },
      { activity_uuid: "activity_proj", name: "Project", kind: "project", weight: 20, handed_in: true, counts_toward_result: true },
    ],
    locked_activity_uuids: [],
    course_result: null,
  };

  test("a quiz is required and marked practice until handed in", () => {
    expect(requirementOf(summary, "activity_quiz")).toEqual({ handedIn: false, practice: true });
  });

  test("a handed-in mini project counts and is not practice", () => {
    expect(requirementOf(summary, "activity_proj")).toEqual({ handedIn: true, practice: false });
  });

  test("a lesson that is not required shows no badge", () => {
    expect(requirementOf(summary, "activity_other")).toBeUndefined();
  });
});
