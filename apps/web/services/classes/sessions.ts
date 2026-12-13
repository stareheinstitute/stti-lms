import { getAPIUrl } from '@services/config/config'
import { RequestBodyWithAuthHeader, errorHandling } from '@services/utils/ts/requests'

/* Weekly timetables, holidays, class sessions and their meeting links. */

async function api<T>(path: string, token: string | undefined, method = 'GET', body?: unknown): Promise<T> {
  const response = await fetch(`${getAPIUrl()}${path}`, RequestBodyWithAuthHeader(method, body ?? null, null, token))
  return errorHandling(response)
}

export type MeetingProviderName = 'google_meet' | 'zoom'
export type MeetingState = 'ready' | 'pending' | 'failed' | 'cancelled'

export interface TimetableRule {
  id: number
  weekday: number // 0 = Monday … 6 = Sunday
  starts_at: string // local wall-clock, "HH:MM"
  duration_minutes: number
  valid_from: string | null
  valid_until: string | null
}

export interface DaysOff {
  id: number
  scope: 'org' | 'intake' | 'class'
  kind: 'holiday' | 'open'
  name: string
  intake_id: number | null
  starts_on: string
  ends_on: string
}

export interface ClassSession {
  session_uuid: string
  title: string | null
  starts_at: string // UTC ISO
  ends_at: string
  status: 'scheduled' | 'cancelled'
  cancel_reason: 'holiday' | 'staff' | null
  source: 'rule' | 'manual'
  edited: boolean
  counts_for_attendance: boolean
  provider: 'none' | 'manual' | MeetingProviderName
  has_link: boolean
}

export interface Timetable {
  live_classes: boolean
  timezone: string
  rules: TimetableRule[]
  exceptions: DaysOff[]
  sessions: ClassSession[]
}

export interface SessionLink {
  provider: ClassSession['provider']
  state: MeetingState
  join_url: string | null
  host_url: string | null
}

export const getTimetable = (classUuid: string, token: string) => api<Timetable>(`class_sessions/${classUuid}`, token)
export const getSchedule = (classUuid: string, token: string) =>
  api<ClassSession[]>(`class_sessions/${classUuid}/schedule`, token)

export const addRule = (
  classUuid: string,
  rule: { weekday: number; starts_at: string; duration_minutes: number },
  token: string,
) => api<TimetableRule>(`class_sessions/${classUuid}/rules`, token, 'POST', rule)
export const removeRule = (classUuid: string, ruleId: number, token: string) =>
  api(`class_sessions/${classUuid}/rules/${ruleId}`, token, 'DELETE')

export const listDaysOff = (orgId: number, token: string) => api<DaysOff[]>(`class_sessions/exceptions?org_id=${orgId}`, token)
export const addDaysOff = (
  day: {
    org_id: number
    scope: DaysOff['scope']
    scope_key?: string | null
    kind?: DaysOff['kind']
    name: string
    starts_on: string
    ends_on: string
  },
  token: string,
) => api<DaysOff>('class_sessions/exceptions', token, 'POST', day)
export const removeDaysOff = (id: number, token: string) => api(`class_sessions/exceptions/${id}`, token, 'DELETE')

export const addSession = (classUuid: string, session: { starts_at: string; ends_at: string; title?: string }, token: string) =>
  api<ClassSession>(`class_sessions/${classUuid}/sessions`, token, 'POST', session)
export const changeSession = (
  classUuid: string,
  sessionUuid: string,
  change: { starts_at?: string; ends_at?: string; title?: string; cancelled?: boolean; counts_for_attendance?: boolean },
  token: string,
) => api<ClassSession>(`class_sessions/${classUuid}/sessions/${sessionUuid}`, token, 'PATCH', change)

export const getSessionLink = (classUuid: string, sessionUuid: string, token: string) =>
  api<SessionLink>(`class_sessions/${classUuid}/sessions/${sessionUuid}/link`, token)
export const setSessionLink = (
  classUuid: string,
  sessionUuid: string,
  link: { join_url: string | null; host_url?: string | null; confirmed_host?: boolean },
  token: string,
) => api(`class_sessions/${classUuid}/sessions/${sessionUuid}/link`, token, 'PUT', link)
export const requestMeeting = (classUuid: string, sessionUuid: string, provider: MeetingProviderName, token: string) =>
  api<{ state: MeetingState; overlaps: string[] }>(
    `class_sessions/${classUuid}/sessions/${sessionUuid}/meeting`,
    token,
    'POST',
    { provider },
  )

export const availableProviders = (orgId: number, token: string) =>
  api<{ providers: MeetingProviderName[] }>(`class_sessions/providers?org_id=${orgId}`, token)

export interface GoogleStatus {
  configured: boolean
  connected: boolean
  account_email: string | null
}
export const googleStatus = (orgId: number, token: string) =>
  api<GoogleStatus>(`integrations/google_meet/status?org_id=${orgId}`, token)
export const googleConnectUrl = (orgId: number, token: string) =>
  api<{ url: string }>(`integrations/google_meet/connect?org_id=${orgId}`, token)
export const googleDisconnect = (orgId: number, token: string) =>
  api(`integrations/google_meet/?org_id=${orgId}`, token, 'DELETE')
