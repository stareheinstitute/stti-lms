import { getAPIUrl } from '@services/config/config'
import { RequestBodyWithAuthHeader, errorHandling } from '@services/utils/ts/requests'

/* Graduation: a student's checklist, the staff eligibility table, exceptions and certificate revocation. */

async function api<T>(path: string, token: string | undefined, method = 'GET', body?: unknown): Promise<T> {
  const response = await fetch(`${getAPIUrl()}graduation/${path}`, RequestBodyWithAuthHeader(method, body ?? null, null, token))
  return errorHandling(response)
}

export type GraduationStage = 'certified' | 'revoked' | 'ready' | 'waiting_for_class_end' | 'in_progress'

export interface ChecklistItem {
  key: string
  label: string
  met: boolean
  detail: string
  ignored: boolean
}

export interface CertificateSummary {
  certificate_uuid: string
  revoked: boolean
  revoked_at: string | null
  issued_by_exception: boolean
}

export interface StudentChecklist {
  class_uuid: string
  student_id: number
  eligible: boolean
  stage: GraduationStage
  items: ChecklistItem[]
  certificate: CertificateSummary | null
  certifies_after_class_ends: boolean
  warnings?: string[]
}

export interface OverviewRow {
  user_id: number
  name: string
  username: string
  eligible: boolean
  stage: GraduationStage
  unmet: { key: string; label: string; detail: string }[]
  certificate: CertificateSummary | null
  exception_pending: boolean
  needs_review: boolean
  review_reason: string | null
}

export interface Overview {
  applies: boolean
  students: OverviewRow[]
  total: number
  warnings: string[]
  certificate_set_up: boolean
  class_has_ended?: boolean
}

export type ExceptionStatus = 'pending' | 'approved' | 'rejected' | 'cancelled' | 'expired'

export interface GraduationException {
  override_uuid: string
  status: ExceptionStatus
  student_id: number
  student: string
  reason: string
  unmet: { key: string; label: string; detail: string }[]
  requested_by: string
  requested_at: string
  decided_by: string
  decided_at: string | null
  decision_note: string | null
  self_approved: boolean
  certificate_uuid: string | null
}

export const getMyChecklist = (classUuid: string, token: string) => api<StudentChecklist>(`classes/${classUuid}/me`, token)
export const getOverview = (classUuid: string, offset: number, token: string) =>
  api<Overview>(`classes/${classUuid}/overview?offset=${offset}`, token)
export const issueNow = (classUuid: string, userId: number, token: string) =>
  api<{ issued: boolean }>(`classes/${classUuid}/students/${userId}/issue`, token, 'POST')
export const getClassExceptions = (classUuid: string, token: string) =>
  api<GraduationException[]>(`classes/${classUuid}/exceptions`, token)
export const requestException = (classUuid: string, userId: number, reason: string, token: string) =>
  api<{ override_uuid: string }>(`classes/${classUuid}/exceptions`, token, 'POST', { user_id: userId, reason })
export const approveException = (uuid: string, confirmUsername: string, note: string, token: string) =>
  api<{ certificate_uuid: string }>(`exceptions/${uuid}/approve`, token, 'POST', { confirm_username: confirmUsername, note })
export const rejectException = (uuid: string, note: string, token: string) =>
  api<{ status: string }>(`exceptions/${uuid}/reject`, token, 'POST', { note })
export const cancelException = (uuid: string, token: string) => api<{ status: string }>(`exceptions/${uuid}/cancel`, token, 'POST')
export const revokeCertificate = (certificateUuid: string, reason: string, token: string) =>
  api<{ revoked: boolean }>(`certificates/${certificateUuid}/revoke`, token, 'POST', { reason })
export const restoreCertificate = (certificateUuid: string, reason: string, token: string) =>
  api<{ revoked: boolean }>(`certificates/${certificateUuid}/restore`, token, 'POST', { reason })
export const keepCertificate = (certificateUuid: string, token: string) =>
  api<{ review_flag: null }>(`certificates/${certificateUuid}/keep`, token, 'POST')
