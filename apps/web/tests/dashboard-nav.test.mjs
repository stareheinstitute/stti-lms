import { describe, expect, test } from "bun:test";

import {
  buildDashboardNav,
  createActions,
  currentDestinationId,
  currentPageId,
  developerPages,
  isCurrentPath,
  usersPages,
} from "../lib/navigation/dashboardNav.ts";
import { reachableHelpLinks } from "../lib/navigation/helpLinks.ts";
import { fitLinks } from "../lib/navigation/fitLinks.ts";
import { courseToContinue } from "../lib/navigation/continueTarget.ts";
import { isCurrentLearnerPage, pagePath } from "../lib/navigation/learnerPath.ts";
import { DEFAULT_THEME_OPTIONS } from "../lib/theme/orgTheme.ts";

const ids = (sections, sectionId) =>
  sections.find((s) => s.id === sectionId).items.map((i) => i.id);

describe("buildDashboardNav", () => {
  test("an admin with every feature on sees Home, Teach and Manage in order", () => {
    const nav = buildDashboardNav({
      isOrgStaff: true,
      canSeeUsers: true,
      features: {
        paths: { enabled: true },
        folders: { enabled: true },
        communities: { enabled: true },
        podcasts: { enabled: true },
      },
      isAvailable: () => true,
    });
    expect(nav.map((s) => s.id)).toEqual(["start", "teach", "manage"]);
    expect(ids(nav, "start")).toEqual(["home"]);
    expect(ids(nav, "teach")).toEqual(["courses", "classes", "assignments", "grading", "paths", "library", "communities", "podcasts"]);
    expect(ids(nav, "manage")).toEqual(["users", "support", "website", "organization", "developers"]);
  });

  test("an instructor sees no management destinations", () => {
    const nav = buildDashboardNav({
      isOrgStaff: false,
      canSeeUsers: false,
      features: {},
      isAvailable: () => true,
    });
    expect(ids(nav, "teach")).toEqual(["courses", "classes", "assignments", "grading"]);
    expect(ids(nav, "manage")).toEqual([]);
  });

  test("turning features on is reachable from Organization", () => {
    const nav = buildDashboardNav({ isOrgStaff: true, canSeeUsers: true, features: undefined, isAvailable: () => false });
    const organization = nav.find((s) => s.id === "manage").items.find((i) => i.id === "organization");
    expect(organization.pages.at(-1).href).toBe("/dash/org/settings/general#features");
  });
});

describe("developerPages", () => {
  test("lists the overview plus only the pages this deployment ships", () => {
    expect(developerPages((feature) => feature === "mcp").map((p) => p.id)).toEqual(["overview", "mcp"]);
  });
});

describe("current page", () => {
  test("Home is current only on the dashboard root, with or without the org prefix", () => {
    expect(isCurrentPath("/dash", "/dash")).toBe(true);
    expect(isCurrentPath("/orgs/stti/dash/", "/dash")).toBe(true);
    expect(isCurrentPath("/dash/courses", "/dash")).toBe(false);
  });

  test("a destination stays current on its sub-pages but not on look-alike paths", () => {
    expect(isCurrentPath("/dash/courses/course/abc/general", "/dash/courses")).toBe(true);
    expect(isCurrentPath("/dash/coursework", "/dash/courses")).toBe(false);
  });

  test("the page builder belongs to Website even though its path sits under the organization", () => {
    const nav = buildDashboardNav({ isOrgStaff: true, canSeeUsers: true, features: {}, isAvailable: () => true });
    expect(currentDestinationId("/dash/org/landing-builder", nav)).toBe("website");
    expect(currentDestinationId("/dash/org/settings/branding", nav)).toBe("organization");
    expect(currentDestinationId("/dash/users/settings/roles", nav)).toBe("users");
  });

  test("the developers overview is current only on its own page", () => {
    const pages = developerPages(() => true);
    expect(currentPageId("/dash/developers", pages)).toBe("overview");
    expect(currentPageId("/dash/developers/mcp", pages)).toBe("mcp");
  });
});

describe("createActions", () => {
  test("offers a course and an invitation to someone who may do both", () => {
    expect(createActions({ canCreateCourse: true, canSeeUsers: true }).map((a) => a.href)).toEqual([
      "/dash/courses?new=true",
      "/dash/users/settings/signups",
    ]);
  });

  test("offers nothing to someone who may do neither", () => {
    expect(createActions({ canCreateCourse: false, canSeeUsers: false })).toEqual([]);
  });
});

describe("reachableHelpLinks", () => {
  test("hides placeholder addresses and keeps real ones", () => {
    const links = reachableHelpLinks([
      { id: "documentation", href: "https://docs.sttihub-app.example", labelKey: "a" },
      { id: "website", href: "https://stti.ac.ke", labelKey: "b" },
    ]);
    expect(links.map((l) => l.id)).toEqual(["website"]);
  });
});

describe("one list of pages", () => {
  test("each settings tab bar is built from the same pages the sidebar shows", async () => {
    const { readFileSync } = await import("node:fs");
    const layout = (name) => readFileSync(`app/orgs/[orgslug]/dash/${name}/layout.tsx`, "utf8");
    expect(layout("users/settings")).toContain("useSectionTabs(params.orgslug, usersPages(isFeatureAvailable), segment)");
    expect(layout("org/settings")).toContain("useSectionTabs(params.orgslug, ORGANIZATION_PAGES, segment)");
    expect(layout("developers")).toContain("developerPages(isFeatureAvailable)");
  });
});

describe("learner header", () => {
  test("every link shows when they all fit", () => {
    expect(fitLinks([80, 80, 80], 300, 4, 70)).toBe(3);
  });

  test("links that do not fit make room for More first", () => {
    // 70 for More, then two links of 84 each reach 238; a third would need 322.
    expect(fitLinks([80, 80, 80, 80], 250, 4, 70)).toBe(2);
    expect(fitLinks([80, 80], 100, 4, 70)).toBe(0);
  });

  test("Continue reopens the unfinished course worked on most recently", () => {
    const picked = courseToContinue([
      { id: "old", completed: false, lastActive: new Date("2026-01-01") },
      { id: "done", completed: true, lastActive: new Date("2026-03-01") },
      { id: "recent", completed: false, lastActive: new Date("2026-02-01") },
    ]);
    expect(picked.id).toBe("recent");
  });

  test("Continue offers nothing when every course is finished or none started", () => {
    expect(courseToContinue([{ completed: true, lastActive: new Date() }])).toBeNull();
    expect(courseToContinue([])).toBeNull();
  });

  test("a course page keeps the Courses link current", () => {
    expect(isCurrentLearnerPage(pagePath("/orgs/stti/course/abc"), "/courses")).toBe(true);
    expect(isCurrentLearnerPage("/courses", "/")).toBe(false);
  });

  test("organizations that never chose a header style get the white header", () => {
    expect(DEFAULT_THEME_OPTIONS.header_style).toBe("white");
  });
});

describe("usersPages", () => {
  test("hides the audit log until the deployment ships it, and lists no provisioning page", () => {
    const without = usersPages((feature) => feature !== "audit_logs").map((page) => page.id);
    const withIt = usersPages(() => true).map((page) => page.id);

    expect(without).not.toContain("audit-logs");
    expect(withIt).toContain("audit-logs");
    expect(withIt).not.toContain("provisioning");
  });
});
