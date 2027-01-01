import { getAPIUrl } from '@services/config/config'
import { RequestBodyWithAuthHeader, errorHandling } from '@services/utils/ts/requests'

/* Gradebook, student progress, dashboards and the audit log. */

async function api<T>(area: 'gradebook' | 'insight', path: string, token: string | undefined): Promise<T> {
  const response = await fetch(`${getAPIUrl()}${area}/${path}`, RequestBodyWithAuthHeader('GET', null, null, token))
  return errorHandling(response)
}

export type CellState = 'not_handed_in' | 'awaiting_grading' | 'graded' | 'formative'

export interface Cell {
  state: CellState
  /** Present only for graded work: a missing score is never zero. */
  percent: number | null
  late: boolean
}

export interface GradebookColumn {
  activity_uuid: string
  name: string
  kind: 'quiz' | 'project' | 'other'
  required: boolean
  weight: number
  counts_toward_overall: boolean
  formative: boolean
}

export interface GradebookRow {
  user_id: number
  name: string
  username: string
  overall: number | null
  cells: Record<string, Cell>
  awaiting_grading: number
}

export interface Gradebook {
  applies: boolean
  columns: GradebookColumn[]
  students: GradebookRow[]
  total: number
}

export interface Mastery {
  name: string
  percent: number
  assignments: number
}

export interface ClassProgress {
  class_uuid: string
  class_name: string
  course_name: string
  columns: GradebookColumn[]
  cells: Record<string, Cell>
  overall: number | null
  mastery: Mastery[]
}

export const GRADEBOOK_PAGE_SIZE = 50

export const getGradebook = (classUuid: string, offset: number, token: string) =>
  api<Gradebook>('gradebook', `classes/${classUuid}?offset=${offset}&limit=${GRADEBOOK_PAGE_SIZE}`, token)
export const getMyProgress = (orgId: number, token: string) =>
  api<{ classes: ClassProgress[] }>('gradebook', `orgs/${orgId}/me/progress`, token)

/** The gradebook as a file the browser saves (the API needs the sign-in header, so a plain link will not do). */
export async function downloadGradebookCsv(classUuid: string, token: string): Promise<void> {
  const response = await fetch(`${getAPIUrl()}gradebook/classes/${classUuid}/export.csv`, RequestBodyWithAuthHeader('GET', null, null, token))
  if (!response.ok) await errorHandling(response)
  const url = URL.createObjectURL(await response.blob())
  const link = document.createElement('a')
  link.href = url
  link.download = `gradebook-${classUuid}.csv`
  link.click()
  URL.revokeObjectURL(url)
}

export interface AttendancePoint {
  session_uuid: string
  title: string | null
  starts_at: string
  attended: number
  counted: number
  percent: number | null
}

export interface AtRiskStudent {
  user_id: number
  name: string
  reasons: string[]
}

export interface ClassDashboard {
  class_uuid: string
  name: string
  status: string
  enrollment: { active: number; completed: number; by_status: Record<string, number> }
  attendance_trend: AttendancePoint[]
  grading_backlog: number
  completion_percent: number | null
  at_risk: AtRiskStudent[]
  at_risk_total: number
}

export interface OrgDashboard {
  empty: boolean
  classes: {
    class_uuid: string
    name: string
    status: string
    active_students: number
    grading_backlog: number
    at_risk_total: number
    completion_percent: number | null
  }[]
  grading_backlog: number
  at_risk_total: number
  totals?: { active_students: number; certificates_issued: number; exceptions_waiting: number }
}

export const getClassDashboard = (classUuid: string, token: string) => api<ClassDashboard>('insight', `dashboards/classes/${classUuid}`, token)
export const getOrgDashboard = (orgId: number, token: string) => api<OrgDashboard>('insight', `dashboards/orgs/${orgId}`, token)

export interface AuditEntry {
  id: number
  at: string
  actor_id: number | null
  actor: string
  action: string
  target_type: string | null
  target_id: string | null
  target_name: string | null
  outcome: 'success' | 'denied' | 'failed'
  reason: string | null
  via: string | null
  before: Record<string, unknown> | null
  after: Record<string, unknown> | null
  details: Record<string, unknown> | null
}

export interface AuditPage {
  entries: AuditEntry[]
  total: number
  failed_writes: number
  retention_days: number
}

export interface AuditFilters {
  action?: string
  outcome?: string
  search?: string
  offset?: number
}

export function getAuditEntries(orgId: number, filters: AuditFilters, token: string) {
  const query = new URLSearchParams()
  Object.entries(filters).forEach(([key, value]) => { if (value !== undefined && value !== '') query.set(key, String(value)) })
  return api<AuditPage>('insight', `audit/orgs/${orgId}?${query.toString()}`, token)
}
