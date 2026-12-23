import { describe, expect, test } from "bun:test";
import { resumableRuns } from "../lib/courses/resumableRuns";

describe("resumableRuns", () => {
  test("offers unfinished courses, the one studied last first", () => {
    const trail = {
      runs: [
        {
          course: { course_uuid: "course_old", name: "Old" },
          course_total_steps: 4,
          update_date: "2026-01-01T00:00:00",
          steps: [{ complete: true, creation_date: "2026-01-02T00:00:00" }],
        },
        {
          course: { course_uuid: "course_recent", name: "Recent" },
          course_total_steps: 3,
          update_date: "2026-01-01T00:00:00",
          steps: [{ complete: true, creation_date: "2026-03-01T00:00:00" }],
        },
      ],
    };

    expect(resumableRuns(trail).map((r) => [r.courseUuid, r.done, r.total, r.percent])).toEqual([
      ["course_recent", 1, 3, 33],
      ["course_old", 1, 4, 25],
    ]);
  });

  test("leaves out finished courses and courses with nothing to do", () => {
    const trail = {
      runs: [
        { course: { course_uuid: "course_done" }, course_total_steps: 1, steps: [{ complete: true }] },
        { course: { course_uuid: "course_empty" }, course_total_steps: 0, steps: [] },
      ],
    };

    expect(resumableRuns(trail)).toEqual([]);
    expect(resumableRuns(undefined)).toEqual([]);
  });
});
