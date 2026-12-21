import { getAPIUrl } from '@services/config/config'
import { RequestBodyWithAuthHeader, errorHandling } from '@services/utils/ts/requests'

/* Project groups of a class, and a learner's view of their own group's work. */

async function api<T>(path: string, token: string | undefined, method = 'GET', body?: unknown): Promise<T> {
  const response = await fetch(`${getAPIUrl()}${path}`, RequestBodyWithAuthHeader(method, body ?? null, null, token))
  return errorHandling(response)
}

export interface GroupMember {
  user_id: number
  name: string
}

export interface ProjectGroup {
  group_uuid: string | null // null: the "No group yet" bucket of students
  name: string
  members: GroupMember[]
}

export interface GroupWork {
  group: { group_uuid: string; name: string; members: GroupMember[] }
  handed_in_by: number | null
  my_status: string
  my_grade: number | null
}

export const getClassGroups = (classUuid: string, token: string) =>
  api<ProjectGroup[]>(`project_groups/class/${classUuid}`, token)
export const createGroup = (classUuid: string, name: string, userIds: number[], token: string) =>
  api<{ group_uuid: string; name: string }>(`project_groups/class/${classUuid}`, token, 'POST', { name, user_ids: userIds })
export const allocateGroups = (classUuid: string, token: string) =>
  api<{ group_uuid: string; name: string }[]>(`project_groups/class/${classUuid}/allocate`, token, 'POST')
export const setGroupMembers = (groupUuid: string, userIds: number[], token: string) =>
  api<{ group_uuid: string; name: string }>(`project_groups/${groupUuid}/members`, token, 'PUT', { user_ids: userIds })
/** A learner's own group, its hand-in and their result for one group assignment. */
export const getGroupWork = (assignmentUuid: string, token: string) =>
  api<GroupWork>(`project_groups/work/${assignmentUuid}`, token)
