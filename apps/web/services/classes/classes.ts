import { getAPIUrl } from '@services/config/config'
import { RequestBodyWithAuthHeader, errorHandling } from '@services/utils/ts/requests'

/* Categories, classes, teaching rules and requests to join. */

async function api<T>(path: string, token: string | undefined, method = 'GET', body?: unknown): Promise<T> {
  const response = await fetch(`${getAPIUrl()}${path}`, RequestBodyWithAuthHeader(method, body ?? null, null, token))
  return errorHandling(response)
}

// ── categories ───────────────────────────────────────────────────────────

export interface Category {
  id: number
  name: string
  slug: string
  position: number
  archived: boolean
}

export const listCategories = (orgId: number, token?: string, includeArchived = false) =>
  api<Category[]>(`categories/?org_id=${orgId}&include_archived=${includeArchived}`, token)
export const createCategory = (orgId: number, name: string, token: string) =>
  api<Category>('categories/', token, 'POST', { org_id: orgId, name })
export const changeCategory = (id: number, change: { name?: string; archived?: boolean }, token: string) =>
  api<Category>(`categories/${id}`, token, 'PATCH', change)
export const removeCategory = (id: number, token: string) =>
  api<{ archived: boolean }>(`categories/${id}`, token, 'DELETE')
export const reorderCategories = (orgId: number, ids: number[], token: string) =>
  api<Category[]>('categories/order', token, 'PUT', { org_id: orgId, category_ids: ids })
export const categoriesOf = (resourceUuid: string, token: string) =>
  api<Category[]>(`categories/resource/${resourceUuid}`, token)
export const setCategoriesOf = (resourceUuid: string, ids: number[], token: string) =>
  api<Category[]>(`categories/resource/${resourceUuid}`, token, 'PUT', { category_ids: ids })

/** The uuids of the courses in any of these categories that the viewer can see. */
export async function courseUuidsInCategories(orgslug: string, ids: number[], token?: string): Promise<Set<string>> {
  const query = ids.map((id) => `category=${id}`).join('&')
  const found = new Set<string>()
  for (let page = 1; page <= 20; page++) {
    const courses = await api<{ course_uuid: string }[]>(`courses/org_slug/${orgslug}/page/${page}/limit/100?${query}`, token)
    courses.forEach((course) => found.add(course.course_uuid))
    if (courses.length < 100) break
  }
  return found
}

// ── classes and intakes ──────────────────────────────────────────────────

export type ClassStatus = 'draft' | 'open' | 'running' | 'completed' | 'archived'
export type EnrollmentStatus = 'active' | 'completed' | 'withdrawn' | 'alumni'

/** The moves the API allows from each status. */
export const NEXT_STATUSES: Record<ClassStatus, ClassStatus[]> = {
  draft: ['open', 'archived'],
  open: ['running', 'draft', 'archived'],
  running: ['completed', 'archived'],
  completed: ['running', 'archived'],
  archived: [],
}

export interface Intake {
  id: number
  name: string
  starts_on: string | null
  archived: boolean
}

export interface ClassSummary {
  class_uuid: string
  name: string
  status: ClassStatus
  intake_id: number | null
  starts_on: string | null
  ends_on: string | null
  target: { kind: 'course' | 'path'; uuid: string; name: string }
  student_count: number
  my_status: EnrollmentStatus | null
  can_manage: boolean
}

export interface Person {
  id: number
  name: string
  username: string
  email?: string
}

export interface Student extends Person {
  status: EnrollmentStatus
  joined_at: string
  is_rep: boolean
}

export interface ClassDetail extends ClassSummary {
  staff: Person[]
  students: Student[] | null
  self_enroll: boolean
  usergroup_id: number | null
}

export interface AddResult {
  email: string
  result: 'added' | 'already_in_class' | 'not_a_member' | 'refused'
  reason?: string
}

export interface NewClass {
  org_id: number
  name: string
  course_uuid?: string
  path_uuid?: string
  intake_id?: number | null
  starts_on?: string | null
  ends_on?: string | null
}

export const listClasses = (orgId: number, token: string) => api<ClassSummary[]>(`classes/?org_id=${orgId}`, token)
export const createClass = (values: NewClass, token: string) => api<ClassDetail>('classes/', token, 'POST', values)
export const getClass = (uuid: string, token: string) => api<ClassDetail>(`classes/${uuid}`, token)
export const setClassStatus = (uuid: string, status: ClassStatus, token: string) =>
  api<ClassDetail>(`classes/${uuid}/status`, token, 'PUT', { status })
export const deleteClass = (uuid: string, token: string) => api(`classes/${uuid}`, token, 'DELETE')
export const addStudents = (uuid: string, emails: string[], token: string) =>
  api<AddResult[]>(`classes/${uuid}/students`, token, 'POST', { emails })
export const importStudents = (uuid: string, csv: string, token: string) =>
  api<AddResult[]>(`classes/${uuid}/students/import`, token, 'POST', { csv })
export const setStudentStatus = (uuid: string, userId: number, status: EnrollmentStatus, token: string) =>
  api(`classes/${uuid}/students/${userId}`, token, 'PUT', { status })
export const setRepresentative = (uuid: string, userId: number, isRep: boolean, token: string) =>
  api(`classes/${uuid}/reps/${userId}`, token, isRep ? 'PUT' : 'DELETE')
export const addClassStaff = (uuid: string, email: string, token: string) =>
  api(`classes/${uuid}/staff`, token, 'POST', { email })
export const removeClassStaff = (uuid: string, userId: number, token: string) =>
  api(`classes/${uuid}/staff/${userId}`, token, 'DELETE')

export const listIntakes = (orgId: number, token: string) => api<Intake[]>(`classes/intakes?org_id=${orgId}`, token)
export const createIntake = (orgId: number, name: string, startsOn: string | null, token: string) =>
  api<Intake>('classes/intakes', token, 'POST', { org_id: orgId, name, starts_on: startsOn })
export const changeIntake = (id: number, change: Partial<Intake>, token: string) =>
  api<Intake>(`classes/intakes/${id}`, token, 'PATCH', change)

// A class's members live in a user group, so its join codes are the group's.
export interface JoinCode {
  id: number
  code: string
  status: 'active' | 'revoked' | 'expired' | 'full'
}

export const listJoinCodes = (usergroupId: number, token: string) =>
  api<{ items: JoinCode[] }>(`usergroups/${usergroupId}/codes`, token)
export const createJoinCode = (usergroupId: number, token: string) =>
  api<JoinCode>(`usergroups/${usergroupId}/codes`, token, 'POST', {})

// ── rules ────────────────────────────────────────────────────────────────

export type RuleScope = 'org' | 'course' | 'path' | 'class'
export type RuleValues = Record<string, Record<string, unknown>>

export interface Rules {
  own: RuleValues
  inherited: RuleValues
  effective: RuleValues
  editable_groups: string[]
}

export const getRules = (scope: RuleScope, key: string, token: string) => api<Rules>(`rules/${scope}/${key}`, token)
export const saveRuleGroup = (scope: RuleScope, key: string, group: string, values: object, token: string) =>
  api<Rules>(`rules/${scope}/${key}/${group}`, token, 'PUT', values)
export const applyRulesToCurrent = (classUuid: string, token: string) =>
  api<{ students: number }>(`rules/class/${classUuid}/apply`, token, 'POST')

// ── requests to join ─────────────────────────────────────────────────────

export interface JoinRequest {
  id: number
  status: 'pending' | 'approved' | 'rejected'
  reason: string
  created_at: string
  name: string
  email: string
  email_verified: boolean
}

export const myJoinRequest = (orgId: number, token: string) =>
  api<{ status: JoinRequest['status'] | null; reason: string }>(`join_requests/mine?org_id=${orgId}`, token)
export const listJoinRequests = (orgId: number, status: JoinRequest['status'], token: string) =>
  api<JoinRequest[]>(`join_requests/?org_id=${orgId}&status=${status}`, token)
export const approveJoinRequest = (id: number, classUuid: string | null, token: string) =>
  api<{ class_error: string | null }>(`join_requests/${id}/approve`, token, 'POST', { class_uuid: classUuid })
export const rejectJoinRequest = (id: number, reason: string, token: string) =>
  api(`join_requests/${id}/reject`, token, 'POST', { reason })
