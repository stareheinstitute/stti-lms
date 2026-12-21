import type { GroupMember, ProjectGroup } from '@services/assessment/projectGroups'

/** The learners with no group yet (the API lists them as the group without a uuid). */
export function ungroupedMembers(groups: ProjectGroup[]): GroupMember[] {
  return groups.find((group) => group.group_uuid === null)?.members ?? []
}

/** The real groups, without the "No group yet" bucket. */
export function realGroups(groups: ProjectGroup[]): ProjectGroup[] {
  return groups.filter((group) => group.group_uuid !== null)
}

/** The member ids of `group` after `userId` joins it. Joining twice changes nothing. */
export function idsWithMember(group: ProjectGroup, userId: number): number[] {
  const ids = group.members.map((member) => member.user_id)
  return ids.includes(userId) ? ids : [...ids, userId]
}

/** The member ids of `group` after `userId` leaves it. */
export function idsWithoutMember(group: ProjectGroup, userId: number): number[] {
  return group.members.map((member) => member.user_id).filter((id) => id !== userId)
}

/** The group a learner is in, if any (the "No group yet" bucket is not a group). */
export function groupOf(groups: ProjectGroup[], userId: number): ProjectGroup | null {
  return realGroups(groups).find((group) => group.members.some((member) => member.user_id === userId)) ?? null
}
