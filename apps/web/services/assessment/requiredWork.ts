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

export interface LearnerResultRow {
  user_id: number
  name: string
  required_total: number
  required_handed_in: number
  locked: number
  released_activity_uuids: string[]
  course_result: number | null
}

export interface CourseResults {
  required: { activity_uuid: string; name: string; kind: 'quiz' | 'project' }[]
  learners: LearnerResultRow[]
}

/** Staff: every enrolled learner's required work and course result. */
export async function getCourseResults(courseUuid: string, accessToken: string) {
  const result = await fetch(
    `${getAPIUrl()}required_work/${courseUuid}/results`,
    RequestBodyWithAuthHeader('GET', null, null, accessToken)
  )
  return getResponseMetadata(result) as Promise<{ success: boolean; data: CourseResults | null; status: number }>
}

export interface RequiredExerciseSummary {
  activity_uuid: string
  name: string
  kind: 'quiz' | 'project' | 'other'
  weight: number | null
}

/** Staff: just the required exercises of a course, cheap enough for the course editor. */
export async function getRequiredExercises(courseUuid: string, accessToken: string) {
  const result = await fetch(
    `${getAPIUrl()}required_work/${courseUuid}/required`,
    RequestBodyWithAuthHeader('GET', null, null, accessToken)
  )
  return getResponseMetadata(result) as Promise<{ success: boolean; data: RequiredExerciseSummary[] | null; status: number }>
}
