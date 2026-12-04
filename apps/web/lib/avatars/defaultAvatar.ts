/**
 * The picture shown for someone who has not uploaded a photo: one for
 * students, one for staff (admins, maintainers and instructors).
 */
export const STUDENT_AVATAR = '/empty_avatar.png'
export const STAFF_AVATAR = '/empty_avatar_staff.png'

/** A role is a staff role when it opens the dashboard. */
export function isStaffRole(role?: { rights?: any } | null): boolean {
  return role?.rights?.dashboard?.action_access === true
}

export function defaultAvatar(isStaff: boolean): string {
  return isStaff ? STAFF_AVATAR : STUDENT_AVATAR
}
