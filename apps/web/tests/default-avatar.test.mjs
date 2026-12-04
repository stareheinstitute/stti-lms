import { describe, expect, mock, test } from "bun:test";
import { existsSync } from "node:fs";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";

import { isStaffRole } from "../lib/avatars/defaultAvatar.ts";

// The signed-in person, set by each test before it renders.
let viewer = { id: 1, username: "me", opensDashboard: false };
mock.module("next/navigation", () => ({ useParams: () => ({ orgslug: "default" }) }));
mock.module("@components/Contexts/LHSessionContext", () => ({
  useLHSession: () => ({ data: { user: { id: viewer.id, username: viewer.username } } }),
}));
mock.module("@components/Hooks/useAdminStatus", () => ({ default: () => ({ isAdmin: viewer.opensDashboard }) }));
mock.module("../components/Objects/UserProfilePopup", () => ({ default: ({ children }) => children }));

const { default: UserAvatar } = await import("../components/Objects/UserAvatar.tsx");
const pictureOf = (props) => renderToStaticMarkup(createElement(UserAvatar, props)).match(/src="([^"]*)"/)[1];

describe("default profile pictures", () => {
  test("a student without a photo sees the student picture", () => {
    viewer = { id: 1, username: "me", opensDashboard: false };
    expect(pictureOf({})).toEndWith("/empty_avatar.png");
  });

  test("an admin or instructor without a photo sees the staff picture", () => {
    viewer = { id: 1, username: "me", opensDashboard: true };
    expect(pictureOf({})).toEndWith("/empty_avatar_staff.png");
    expect(pictureOf({ userId: "1", predefined_avatar: "empty" })).toEndWith("/empty_avatar_staff.png");
  });

  test("someone else never borrows the viewer's role", () => {
    viewer = { id: 1, username: "me", opensDashboard: true };
    expect(pictureOf({ userId: "2", predefined_avatar: "empty" })).toEndWith("/empty_avatar.png");
    expect(pictureOf({ predefined_avatar: "empty" })).toEndWith("/empty_avatar.png");
  });

  test("a list that knows the role chooses the picture", () => {
    viewer = { id: 1, username: "me", opensDashboard: false };
    expect(pictureOf({ userId: "2", predefined_avatar: "empty", staff: true })).toEndWith("/empty_avatar_staff.png");
  });

  test("an uploaded photo is kept", () => {
    viewer = { id: 1, username: "me", opensDashboard: true };
    expect(pictureOf({ avatar_url: "https://example.org/me.jpg" })).toBe("https://example.org/me.jpg");
  });

  test("staff roles are the ones that open the dashboard", () => {
    expect(isStaffRole({ rights: { dashboard: { action_access: true } } })).toBe(true);
    expect(isStaffRole({ rights: { dashboard: { action_access: false } } })).toBe(false);
    expect(isStaffRole(undefined)).toBe(false);
  });

  test("both pictures are shipped", () => {
    expect(existsSync("public/empty_avatar.png")).toBe(true);
    expect(existsSync("public/empty_avatar_staff.png")).toBe(true);
  });
});
