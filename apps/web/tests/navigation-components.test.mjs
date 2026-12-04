import { describe, expect, test } from "bun:test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";

import { Breadcrumbs } from "../components/Objects/Breadcrumbs/Breadcrumbs.tsx";
import SkipLink from "../components/Navigation/SkipLink.tsx";
import NavSection from "../components/Navigation/NavSection.tsx";

describe("Breadcrumbs", () => {
  test("a single crumb draws nothing", () => {
    const html = renderToStaticMarkup(createElement(Breadcrumbs, { items: [{ label: "Users", href: "/dash/users" }] }));
    expect(html).toBe("");
  });

  test("phones get a way back to the nearest parent, and the last crumb is the current page", () => {
    const html = renderToStaticMarkup(
      createElement(Breadcrumbs, {
        items: [{ label: "Courses", href: "/dash/courses" }, { label: "Web basics", href: "/dash/courses/web" }, { label: "Content" }],
      }),
    );
    expect(html).toMatch(/data-back="" [^>]*href="\/dash\/courses\/web"|href="\/dash\/courses\/web"[^>]*data-back=""/);
    expect(html).toMatch(/aria-current="page"[^>]*>(<[^>]+>)*Content/);
  });
});

describe("SkipLink", () => {
  test("jumps to the shell's main content", () => {
    expect(renderToStaticMarkup(createElement(SkipLink))).toContain('href="#lh-main"');
  });
});

describe("NavSection", () => {
  test("a collapsed section keeps its name for screen readers but shows no title text", () => {
    const html = renderToStaticMarkup(createElement(NavSection, { label: "Teach", collapsed: true }, "rows"));
    expect(html).toContain('aria-label="Teach"');
    expect(html).not.toContain(">Teach<");
  });
});
