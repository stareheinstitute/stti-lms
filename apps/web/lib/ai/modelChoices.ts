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

/** OpenRouter's free models end in ":free" (plus its free router); only these use the daily free-call limits. */
export function isFreeModel(name: string): boolean {
  return name.endsWith(':free') || name === 'openrouter/free'
}

/** Adds a backup model at the end of the order; skips the main model, repeats, and anything past the maximum. */
export function addFallback(current: string[], primary: string | null, name: string): string[] {
  const clean = name.trim()
  if (!clean || clean === primary || current.includes(clean) || current.length >= MAX_FALLBACKS) return current
  return [...current, clean]
}
