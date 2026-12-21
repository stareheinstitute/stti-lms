import { getAPIUrl } from '@services/config/config'
import { RequestBodyWithAuthHeader, getResponseMetadata } from '@services/utils/ts/requests'

/** Staff: give one learner until a later time. `until` is an ISO timestamp. */
export async function grantExtension(
  assignmentUuid: string,
  userId: number,
  body: { until: string; reason: string },
  accessToken: string
) {
  const result = await fetch(
    `${getAPIUrl()}assignment_extensions/${assignmentUuid}/${userId}`,
    RequestBodyWithAuthHeader('PUT', body, null, accessToken)
  )
  return getResponseMetadata(result)
}

export interface DeadlineState {
  state: 'no_deadline' | 'open' | 'late' | 'closed'
  due_at: string | null
  extended_until: string | null
  deadline: string | null
  late_minutes: number
  penalty_percent: number
  max_penalty_percent: number
}

/** The signed-in learner's own deadline verdict for one assignment. */
export async function getMyDeadline(assignmentUuid: string, accessToken: string) {
  const result = await fetch(
    `${getAPIUrl()}assignment_extensions/${assignmentUuid}/mine`,
    RequestBodyWithAuthHeader('GET', null, null, accessToken)
  )
  return getResponseMetadata(result) as Promise<{ success: boolean; data: DeadlineState | null; status: number }>
}
