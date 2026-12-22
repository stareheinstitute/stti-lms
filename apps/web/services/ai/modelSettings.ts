import { getAPIUrl } from '@services/config/config'
import { RequestBodyWithAuthHeader, getResponseMetadata } from '@services/utils/ts/requests'

export interface FreeModel {
  id: string
  name: string
  context_length: number
  accepts_images: boolean
  supports_tools: boolean
  supports_structured_output: boolean
  suits_grading: boolean
  description: string
}

export interface ModelSettings {
  primary_model: string | null
  fallback_models: string[]
  daily_call_limit: number | null
  per_user_daily_limit: number | null
  default_daily_call_limit: number
  default_per_user_daily_limit: number
  models: FreeModel[]
}

export type ModelSettingsChange = Pick<
  ModelSettings,
  'primary_model' | 'fallback_models' | 'daily_call_limit' | 'per_user_daily_limit'
>

type Reply = { success: boolean; data: ModelSettings | null; status: number }

/** The free OpenRouter models plus the saved choices. `refresh` re-reads OpenRouter's list. */
export async function getModelSettings(orgId: number, accessToken: string, refresh = false) {
  const result = await fetch(
    `${getAPIUrl()}ai_model_settings?org_id=${orgId}${refresh ? '&refresh=true' : ''}`,
    RequestBodyWithAuthHeader('GET', null, null, accessToken)
  )
  return getResponseMetadata(result) as Promise<Reply>
}

export async function saveModelSettings(orgId: number, change: ModelSettingsChange, accessToken: string) {
  const result = await fetch(
    `${getAPIUrl()}ai_model_settings?org_id=${orgId}`,
    RequestBodyWithAuthHeader('PUT', change, null, accessToken)
  )
  return getResponseMetadata(result) as Promise<Reply>
}
