// Who holds a managing role, and where an auth flow lands by default.

import { describe, expect, test } from "bun:test";

import {
  hasManagingRoleFromSession,
} from "../components/Hooks/useAdminStatus.tsx";
import { defaultPostAuthPath } from "../services/auth/redirects.ts";

const role = (orgId, canUpdateOrg, extra = {}) => ({
  org: { id: orgId, org_uuid: `org_${orgId}`, ...extra },
  role: { rights: { organizations: { action_update: canUpdateOrg } } },
});
const session = (roles, user = {}) => ({ data: { user, roles } });

describe("hasManagingRoleFromSession", () => {
  test("only an org-managing role in that org counts, not backoffice", () => {
    const s = session([role(1, false), role(2, true)], { is_backoffice_staff: true });
    expect(hasManagingRoleFromSession(s, 1)).toBe(false);
    expect(hasManagingRoleFromSession(s, 2)).toBe(true);
    expect(hasManagingRoleFromSession(s, 3)).toBe(false);
  });
});

describe("defaultPostAuthPath", () => {
  test("a school's own host lands on the school", () => {
    expect(defaultPostAuthPath({ id: 1, slug: "acme" })).toBe("/");
  });

  test("the org-less apex lands on /home", () => {
    expect(defaultPostAuthPath(null)).toBe("/home");
    expect(defaultPostAuthPath(undefined)).toBe("/home");
  });
});
