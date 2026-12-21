import { describe, expect, test } from "bun:test";

import {
  clampWeight,
  formatResult,
  isLockedByRequiredWork,
  nextRequiredItem,
  readRequirementFlags,
  withRequirementFlags,
  workKindOf,
} from "../lib/assessment/requirements.ts";
import { joinDueDate, lateDuration, lateSummary, splitDueDate } from "../lib/assessment/deadline.ts";
import { canRetry, queueStateOf, sortQueue } from "../lib/assessment/gradingQueue.ts";
import { groupOf, idsWithMember, idsWithoutMember, ungroupedMembers } from "../lib/assessment/groups.ts";

describe("required work flags", () => {
  test("an assignment of quiz tasks only is a quiz; anything else is a project", () => {
    expect(workKindOf(["QUIZ", "QUIZ"])).toBe("quiz");
    expect(workKindOf(["QUIZ", "FILE_SUBMISSION"])).toBe("project");
    expect(workKindOf([])).toBe("project");
  });

  test("a weight is kept to 1-100 and falls back to 10 when it is not a number", () => {
    expect(clampWeight(0)).toBe(1);
    expect(clampWeight(250)).toBe(100);
    expect(clampWeight("abc")).toBe(10);
    expect(clampWeight(12.6)).toBe(13);
  });

  test("saving flags keeps every other detail and drops the weight of a quiz", () => {
    const details = { color: "blue", weight: 40 };
    const flags = { required: true, weight: 40, isCheckpoint: true, isFinal: false };

    const project = withRequirementFlags(details, flags, "project");
    const quiz = withRequirementFlags(details, flags, "quiz");

    expect(project).toEqual({ color: "blue", weight: 40, required: true, is_checkpoint: true, is_final: false });
    expect(quiz.weight).toBeUndefined();
    expect(quiz.color).toBe("blue");
  });

  test("flags that were never set read as not required with the default weight", () => {
    expect(readRequirementFlags(null)).toEqual({ required: false, weight: 10, isCheckpoint: false, isFinal: false });
  });

  test("the next required exercise is the first one not handed in", () => {
    const summary = {
      items: [
        { activity_uuid: "a", handed_in: true },
        { activity_uuid: "b", handed_in: false },
        { activity_uuid: "c", handed_in: false },
      ],
      locked_activity_uuids: ["c"],
      course_result: null,
    };

    expect(nextRequiredItem(summary).activity_uuid).toBe("b");
    expect(isLockedByRequiredWork(summary, "c")).toBe(true);
    expect(isLockedByRequiredWork(null, "c")).toBe(false);
  });

  test("a result shows as a percentage and as nothing when there is none", () => {
    expect(formatResult(72.5)).toBe("72.5%");
    expect(formatResult(80)).toBe("80%");
    expect(formatResult(null)).toBeNull();
  });
});

describe("deadline form", () => {
  test("a stored date and time split for the two inputs and join back", () => {
    expect(splitDueDate("2026-03-04T17:30")).toEqual({ date: "2026-03-04", time: "17:30" });
    expect(joinDueDate({ date: "2026-03-04", time: "17:30" })).toBe("2026-03-04T17:30");
  });

  test("a date alone stays a date alone, and a time without a date is dropped", () => {
    expect(joinDueDate(splitDueDate("2026-03-04"))).toBe("2026-03-04");
    expect(joinDueDate({ date: "", time: "09:00" })).toBeNull();
    expect(splitDueDate("next Friday")).toEqual({ date: "", time: "" });
  });

  test("lateness is reported only for a hand-in that was late", () => {
    expect(lateSummary(0, 0)).toBeNull();
    expect(lateSummary(90, 20)).toEqual({ minutes: 90, penaltyPercent: 20 });
    expect(lateDuration(1500)).toEqual({ days: 1, hours: 1, minutes: 0 });
  });
});

describe("grading queue", () => {
  const row = (overrides) => ({ ai_mode: "SUGGEST", ai_status: null, ai_error: null, handed_in_at: "2026-01-02T00:00:00Z", ...overrides });

  test("states follow what the AI did", () => {
    expect(queueStateOf(row({ ai_mode: "OFF" }))).toBe("manual");
    expect(queueStateOf(row({ ai_error: "empty repository" }))).toBe("needs_teacher");
    expect(queueStateOf(row({ ai_status: "DRAFT" }))).toBe("suggestion_ready");
    expect(queueStateOf(row())).toBe("queued");
  });

  test("only a failed or not-yet-started AI grade can be retried", () => {
    expect(canRetry(row({ ai_error: "x" }))).toBe(true);
    expect(canRetry(row())).toBe(true);
    expect(canRetry(row({ ai_status: "DRAFT" }))).toBe(false);
    expect(canRetry(row({ ai_mode: "OFF" }))).toBe(false);
  });

  test("hand-ins that need a person come first, oldest first inside a group", () => {
    const rows = [
      row({ id: "manual", ai_mode: "OFF", handed_in_at: "2026-01-01T00:00:00Z" }),
      row({ id: "failed-new", ai_error: "x", handed_in_at: "2026-01-05T00:00:00Z" }),
      row({ id: "failed-old", ai_error: "x", handed_in_at: "2026-01-03T00:00:00Z" }),
    ];

    expect(sortQueue(rows).map((r) => r.id)).toEqual(["failed-old", "failed-new", "manual"]);
  });
});

describe("groups", () => {
  const groups = [
    { group_uuid: "g1", name: "Team 1", members: [{ user_id: 1, name: "A" }, { user_id: 2, name: "B" }] },
    { group_uuid: null, name: "No group yet", members: [{ user_id: 3, name: "C" }] },
  ];

  test("ungrouped learners are the bucket without a uuid", () => {
    expect(ungroupedMembers(groups).map((m) => m.user_id)).toEqual([3]);
    expect(groupOf(groups, 2).name).toBe("Team 1");
    expect(groupOf(groups, 3)).toBeNull();
  });

  test("joining twice changes nothing and leaving removes only that learner", () => {
    expect(idsWithMember(groups[0], 3)).toEqual([1, 2, 3]);
    expect(idsWithMember(groups[0], 1)).toEqual([1, 2]);
    expect(idsWithoutMember(groups[0], 1)).toEqual([2]);
  });
});
