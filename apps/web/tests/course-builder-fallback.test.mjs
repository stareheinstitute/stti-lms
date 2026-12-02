import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";

const read = (p) => readFileSync(new URL(`../${p}`, import.meta.url), "utf8");

// The AI option always opens the classic AI course creator and its
// /ai/courseplanning API; there is no separate course builder.
describe("AI course creation", () => {
  test("the courses page opens the classic creator only", () => {
    const source = read("app/orgs/[orgslug]/dash/courses/_components/CourseCreationModals.tsx");
    expect(source).toMatch(/<AICourseCreationModal/);
    expect(source).not.toMatch(/CourseBuilderModal|COURSE_BUILDER_AVAILABLE/);
  });
});
