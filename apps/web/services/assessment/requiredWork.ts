import { getAPIUrl } from '@services/config/config'
import { RequestBodyWithAuthHeader, getResponseMetadata } from '@services/utils/ts/requests'
import type { RequiredWorkSummary } from '@/lib/assessment/requirements'

/** The signed-in learner's required exercises, what is locked and their course result. */
export async function getRequiredWork(courseUuid: string, accessToken: string) {
  const result = await fetch(
    `${getAPIUrl()}required_work/${courseUuid}`,
    RequestBodyWithAuthHeader('GET', null, null, accessToken)
  )
  return getResponseMetadata(result) as Promise<{ success: boolean; data: RequiredWorkSummary | null; status: number }>
}

/** Staff: checkpoints, quizzes and the final project of a course, with warnings. */
export async function getCourseMarks(courseUuid: string, accessToken: string) {
  const result = await fetch(
    `${getAPIUrl()}required_work/${courseUuid}/marks`,
    RequestBodyWithAuthHeader('GET', null, null, accessToken)
  )
  return getResponseMetadata(result)
}

/** Staff: release one learner from one required exercise. A reason is required. */
export async function releaseLearner(
  courseUuid: string,
  body: { user_id: number; activity_uuid: string; reason: string },
  accessToken: string
) {
  const result = await fetch(
    `${getAPIUrl()}required_work/${courseUuid}/overrides`,
    RequestBodyWithAuthHeader('PUT', body, null, accessToken)
  )
  return getResponseMetadata(result)
}
