import { getAPIUrl } from '@services/config/config'
import { RequestBodyWithAuthHeader, errorHandling } from '@services/utils/ts/requests'

/* Marking attendance and reading it back. */

async function api<T>(path: string, token: string | undefined, method = 'GET', body?: unknown): Promise<T> {
  const response = await fetch(`${getAPIUrl()}${path}`, RequestBodyWithAuthHeader(method, body ?? null, null, token))
  return errorHandling(response)
}

export type AttendanceStatus = 'present' | 'late' | 'absent' | 'excused'
export const ATTENDANCE_STATUSES: AttendanceStatus[] = ['present', 'late', 'absent', 'excused']

export interface AttendanceSummary {
  attended: number
  absent: number
  excused_excluded: number
  unmarked: number
  /** null when nothing could be judged: show "not available", never 0 or 100. */
  percent: number | null
}

export interface RosterStudent {
  user_id: number
  name: string
  status: AttendanceStatus | null
}

export interface Roster {
  cancelled: boolean
  marking_as: 'staff' | 'representative'
  students: RosterStudent[]
}

export interface ClassSummaryPage {
  total: number
  page_size: number
  sessions: { session_uuid: string; starts_at: string; title: string | null; id: number }[]
  students: { user_id: number; name: string; summary: AttendanceSummary; marks: Record<string, AttendanceStatus> }[]
}

export interface MyClassAttendance {
  class_uuid: string
  class_name: string
  user_id: number
  summary: AttendanceSummary
  sessions: { session_uuid: string; starts_at: string; title: string | null; cancelled: boolean; counts: boolean; status: AttendanceStatus | null }[]
  markable: { session_uuid: string; starts_at: string; title: string | null }[]
}

export const getRoster = (classUuid: string, sessionUuid: string, token: string) =>
  api<Roster>(`attendance/${classUuid}/sessions/${sessionUuid}`, token)
export const saveMarks = (
  classUuid: string,
  sessionUuid: string,
  marks: { user_id: number; status: AttendanceStatus }[],
  token: string,
) => api<{ saved: number }>(`attendance/${classUuid}/sessions/${sessionUuid}`, token, 'PUT', { marks })
export const getClassSummary = (classUuid: string, page: number, token: string) =>
  api<ClassSummaryPage>(`attendance/${classUuid}/summary?page=${page}`, token)
export const getMyAttendance = (orgId: number, token: string) =>
  api<MyClassAttendance[]>(`attendance/mine?org_id=${orgId}`, token)

/** Saves the server-made spreadsheet file through the browser. */
export async function downloadClassReport(classUuid: string, token: string): Promise<void> {
  const response = await fetch(`${getAPIUrl()}attendance/${classUuid}/report.csv`, RequestBodyWithAuthHeader('GET', null, null, token))
  if (!response.ok) throw await response.json().catch(() => ({ detail: response.statusText }))
  const url = URL.createObjectURL(await response.blob())
  const link = document.createElement('a')
  link.href = url
  link.download = `attendance-${classUuid}.csv`
  link.click()
  URL.revokeObjectURL(url)
}
