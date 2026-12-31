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

export interface AiProvider {
  id: number
  slug: string
  label: string
  kind: string
  base_url: string | null
  models: string[]
  has_key: boolean
  /** Last four characters of the stored key; the key itself is never sent to the browser. */
  key_hint: string | null
}

export interface ProviderKind {
  id: string
  label: string
  needs_base_url: boolean
  needs_key: boolean
}

export interface ModelSettings {
  primary_model: string | null
  fallback_models: string[]
  daily_call_limit: number | null
  per_user_daily_limit: number | null
  default_daily_call_limit: number
  default_per_user_daily_limit: number
  /** The saved provider AI runs on; null means the server's own configuration. */
  provider_id: number | null
  providers: AiProvider[]
  provider_kinds: ProviderKind[]
  /** OpenRouter's free models; only filled when the server itself runs on OpenRouter. */
  models: FreeModel[]
}

export type ModelSettingsChange = Pick<
  ModelSettings,
  'primary_model' | 'fallback_models' | 'daily_call_limit' | 'per_user_daily_limit' | 'provider_id'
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

export interface ProviderCreate {
  label: string
  kind: string
  base_url?: string | null
  api_key?: string | null
  models?: string[]
}

/** `api_key` omitted keeps the stored key; `base_url` "" clears the address. */
export type ProviderUpdate = Partial<Pick<ProviderCreate, 'label' | 'base_url' | 'api_key' | 'models'>>

type ProviderReply = { success: boolean; data: AiProvider | null; status: number; error?: string }

async function providerRequest(method: string, path: string, body: unknown, accessToken: string) {
  const result = await fetch(`${getAPIUrl()}ai_model_settings/${path}`, RequestBodyWithAuthHeader(method, body, null, accessToken))
  return getResponseMetadata(result)
}

export async function createProvider(orgId: number, body: ProviderCreate, accessToken: string) {
  return (await providerRequest('POST', `providers?org_id=${orgId}`, body, accessToken)) as ProviderReply
}

export async function updateProvider(orgId: number, id: number, body: ProviderUpdate, accessToken: string) {
  return (await providerRequest('PATCH', `providers/${id}?org_id=${orgId}`, body, accessToken)) as ProviderReply
}

export async function deleteProvider(orgId: number, id: number, accessToken: string) {
  return providerRequest('DELETE', `providers/${id}?org_id=${orgId}`, null, accessToken)
}

/** Asks the provider which models its key can use; also proves the key works. */
export async function fetchProviderModels(orgId: number, id: number, accessToken: string) {
  return (await providerRequest('POST', `providers/${id}/models?org_id=${orgId}`, null, accessToken)) as {
    success: boolean
    data: { models: string[] } | null
    status: number
    error?: string
  }
}

/** The server's explanation of a failed call (its `detail`), or the fallback text. */
export function errorDetail(reply: { data?: unknown } | null | undefined, fallback: string): string {
  const detail = (reply?.data as { detail?: unknown } | null | undefined)?.detail
  return typeof detail === 'string' ? detail : fallback
}

export interface ModelTestResult {
  ok: boolean
  model: string
  reply?: string
  milliseconds?: number
  error?: string
  /** What was sent: provider kind and address, model, prompt. Never the API key. */
  request?: Record<string, unknown>
  /** What came back: the model messages and token usage, or the provider's error, status and body. */
  response?: Record<string, unknown>
}

/** Asks one tiny question on the draft provider and model; nothing is saved. */
export async function testModel(orgId: number, body: { provider_id: number | null; model: string | null }, accessToken: string) {
  const result = await fetch(
    `${getAPIUrl()}ai_model_settings/test?org_id=${orgId}`,
    RequestBodyWithAuthHeader('POST', body, null, accessToken)
  )
  return getResponseMetadata(result) as Promise<{ success: boolean; data: ModelTestResult | null; status: number }>
}
