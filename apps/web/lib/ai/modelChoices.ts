/** The most fallback models the server accepts (see MAX_FALLBACKS in model_settings.py). */
export const MAX_FALLBACKS = 5

/** A whole number from the limit field, or null (use the default) when empty or not a positive number. */
export function parseLimit(text: string): number | null {
  const value = Number.parseInt(text.trim(), 10)
  return Number.isInteger(value) && value > 0 ? value : null
}

/** Adds the model to the end of the fallback order, or removes it; stops at the maximum. */
export function toggleFallback(current: string[], modelId: string): string[] {
  if (current.includes(modelId)) return current.filter((id) => id !== modelId)
  return current.length >= MAX_FALLBACKS ? current : [...current, modelId]
}
