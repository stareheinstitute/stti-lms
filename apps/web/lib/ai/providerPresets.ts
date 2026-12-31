/** A provider an administrator can start from; "custom" covers any other OpenAI-compatible service. */
export interface ProviderPreset {
  id: string
  label: string
  /** The server-side kind this preset saves as. */
  kind: string
  /** Prefilled address; empty when the administrator must supply one. */
  baseUrl: string
  keyUrl?: string
}

export const PROVIDER_PRESETS: ProviderPreset[] = [
  { id: 'gemini', label: 'Google Gemini', kind: 'google', baseUrl: '', keyUrl: 'https://aistudio.google.com/apikey' },
  { id: 'openai', label: 'OpenAI', kind: 'openai', baseUrl: '', keyUrl: 'https://platform.openai.com/api-keys' },
  { id: 'anthropic', label: 'Anthropic Claude', kind: 'anthropic', baseUrl: '', keyUrl: 'https://console.anthropic.com/settings/keys' },
  { id: 'openrouter', label: 'OpenRouter', kind: 'openrouter', baseUrl: '', keyUrl: 'https://openrouter.ai/keys' },
  { id: 'mistral', label: 'Mistral', kind: 'mistral', baseUrl: '' },
  { id: 'deepseek', label: 'DeepSeek', kind: 'deepseek', baseUrl: '' },
  { id: 'moonshot', label: 'Moonshot (Kimi)', kind: 'moonshot', baseUrl: '' },
  { id: 'groq', label: 'Groq', kind: 'openai_compatible', baseUrl: 'https://api.groq.com/openai/v1' },
  { id: 'together', label: 'Together AI', kind: 'openai_compatible', baseUrl: 'https://api.together.xyz/v1' },
  { id: 'xai', label: 'xAI Grok', kind: 'openai_compatible', baseUrl: 'https://api.x.ai/v1' },
  { id: 'inferway', label: 'Inferway', kind: 'openai_compatible', baseUrl: '' },
  { id: 'custom', label: 'Other (OpenAI-compatible)', kind: 'openai_compatible', baseUrl: '' },
]

/** Model names from free text: one per line or separated by commas, blanks and repeats dropped. */
export function parseModelNames(text: string): string[] {
  const names = text.split(/[\n,]/).map((name) => name.trim()).filter(Boolean)
  return names.filter((name, index) => names.indexOf(name) === index)
}
