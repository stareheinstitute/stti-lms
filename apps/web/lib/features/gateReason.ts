/**
 * Why a feature gate blocks, as a pure function.
 *
 * Kept out of the hook so the rules can be tested directly and so a surface
 * that hosts the toggle for its own feature can opt out of the `disabled`
 * branch.
 */

export type GateReason = 'unavailable' | 'disabled'

/** Who turned an available feature off: the org itself, or the platform. */
export type DisabledBy = 'org' | 'platform'

export interface ResolvedFeaturePayload {
  enabled?: boolean
  /** False means this installation does not offer the feature. */
  available?: boolean
  limit?: number
  disabled_by?: DisabledBy | null
}

export interface GateReasonInput {
  /** org.config.config.resolved_features[feature], or undefined/null when absent. */
  resolved?: ResolvedFeaturePayload | null
  /** Whether the app ships the feature; the answer when the API says nothing. */
  shipped: boolean
  /** False while the org (and therefore resolved_features) has not loaded yet. */
  orgLoaded?: boolean
  /**
   * Opt-in escape hatch for a surface that HOSTS the toggle controlling this
   * very feature. Suppresses ONLY the 'disabled' reason.
   */
  allowWhenDisabled?: boolean
}

export interface GateReasonResult {
  /** Effective enabled flag from the backend (overrides and admin toggles). */
  enabled: boolean
  /** True while the org config has not arrived yet; nothing is decided. */
  loading: boolean
  /** Why the gate blocks the user, or undefined when the feature is granted. */
  reason?: GateReason
  /** Set with reason 'disabled' when the backend says who turned it off. */
  disabledBy?: DisabledBy
}

export function resolveGateReason(input: GateReasonInput): GateReasonResult {
  const { resolved, shipped, orgLoaded, allowWhenDisabled } = input
  const loading = orgLoaded === false
  const enabled = resolved?.enabled !== false
  // Undecided while loading, so no "not available" card flashes before the answer.
  const available = resolved?.available ?? (loading || shipped)

  let reason: GateReason | undefined
  if (!available) reason = 'unavailable'
  else if (!enabled && !allowWhenDisabled) reason = 'disabled'

  const disabledBy = reason === 'disabled' ? resolved?.disabled_by ?? undefined : undefined

  return { enabled, loading, reason, disabledBy }
}
