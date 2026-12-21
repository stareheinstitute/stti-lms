import { getAPIUrl } from '@services/config/config'
import { RequestBodyWithAuthHeader, getResponseMetadata } from '@services/utils/ts/requests'

export interface WaitingHandIn {
  assignment_uuid: string
  assignment_title: string
  course_uuid: string
  user_id: number
  learner: string
  handed_in_at: string
  ai_mode: 'OFF' | 'SUGGEST' | 'AUTO'
  ai_status: string | null
  ai_error: string | null
}

export interface RubricCriterion {
  name: string
  points: number
  description: string
}

export interface RubricTemplate {
  id: number
  name: string
  criteria: RubricCriterion[]
  instructions: string
}

export async function getWaitingHandIns(orgId: number, accessToken: string) {
  const result = await fetch(
    `${getAPIUrl()}grading?org_id=${orgId}`,
    RequestBodyWithAuthHeader('GET', null, null, accessToken)
  )
  return getResponseMetadata(result) as Promise<{ success: boolean; data: WaitingHandIn[] | null; status: number }>
}

export async function retryHandIn(assignmentUuid: string, userId: number, accessToken: string) {
  const result = await fetch(
    `${getAPIUrl()}grading/retry`,
    RequestBodyWithAuthHeader('POST', { assignment_uuid: assignmentUuid, user_id: userId }, null, accessToken)
  )
  return getResponseMetadata(result)
}

export async function listRubricTemplates(orgId: number, accessToken: string) {
  const result = await fetch(
    `${getAPIUrl()}rubric_templates?org_id=${orgId}`,
    RequestBodyWithAuthHeader('GET', null, null, accessToken)
  )
  return getResponseMetadata(result) as Promise<{ success: boolean; data: RubricTemplate[] | null; status: number }>
}

export async function createRubricTemplate(
  orgId: number,
  body: { name: string; criteria: RubricCriterion[] },
  accessToken: string
) {
  const result = await fetch(
    `${getAPIUrl()}rubric_templates?org_id=${orgId}`,
    RequestBodyWithAuthHeader('POST', body, null, accessToken)
  )
  return getResponseMetadata(result)
}

export async function deleteRubricTemplate(templateId: number, accessToken: string) {
  const result = await fetch(
    `${getAPIUrl()}rubric_templates/${templateId}`,
    RequestBodyWithAuthHeader('DELETE', null, null, accessToken)
  )
  return getResponseMetadata(result)
}
