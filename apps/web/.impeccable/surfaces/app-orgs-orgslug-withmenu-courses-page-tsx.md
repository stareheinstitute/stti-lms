---
version: 1
slug: "app-orgs-orgslug-withmenu-courses-page-tsx"
primary_target: "app/orgs/[orgslug]/(withmenu)/courses/page.tsx"
related_targets: ["app/orgs/[orgslug]/(withmenu)/course/[courseuuid]/page.tsx","app/orgs/[orgslug]/dash/courses/page.tsx"]
---

# Courses pages

Mode: Operate. Learner catalogue `/courses`, course page `/course/[uuid]`, staff list `/dash/courses`.

Owner's choices (2026-12-10): redesign all three; learners' main job is "continue my course"; same brand (cobalt, Lexend, Plus Jakarta Sans, Doodle icons), new layout; layout "Resume first". Make it simple, clear, sleek and premium.

## Direction contract

THESIS: One large panel says what to do next; everything else is quieter. Refuses the page that opens on a wall of equal cards or a row of stat tiles.

OWN-WORLD: The product's light, quiet world: white panels on grey, hairline rows, soft 16px corners, cobalt only on the one main action and progress, Lexend headings over Plus Jakarta Sans, neutral Doodle icons.

STORY: A learner sees the course they were in and the next lesson, presses Continue; otherwise browses below. Staff see unfinished drafts first, then every course in one clean list.

FIRST VIEWPORT: Catalogue: title and search; a wide resume panel (image, course name, next lesson, progress, Continue) with other started courses as compact rows beside it; "All courses" grid under. Nothing started: browsing only. Course page: title, facts, progress and Start/Continue at top, lessons straight under. Dashboard: header with New course, drafts to finish, one filter row, one list.

FORM: Resume first, candidate 5 of the ordered list, concept seed bfac20e0, code-led.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
