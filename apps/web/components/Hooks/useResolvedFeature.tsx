import { useOrg } from '@components/Contexts/OrgContext'
import { isFeatureAvailable } from '@services/features/availability'
import { FeatureKey } from '@services/features/featureMetadata'
import { GateReasonResult, resolveGateReason } from '@lib/features/gateReason'

export type ResolvedFeatureState = GateReasonResult

export interface UseResolvedFeatureOptions {
  /**
   * For a surface that HOSTS the toggle controlling this very feature: keep it
   * rendered while the feature is off, so the switch that turns it back on
   * stays reachable.
   */
  allowWhenDisabled?: boolean
}

/**
 * Centralized read of org.config.config.resolved_features for one feature.
 * Replaces ad-hoc `org?.config?.config?.resolved_features?.X` lookups.
 */
export function useResolvedFeature(
  feature: FeatureKey,
  options?: UseResolvedFeatureOptions
): ResolvedFeatureState {
  const org = useOrg() as any

  return resolveGateReason({
    resolved: org?.config?.config?.resolved_features?.[feature],
    shipped: isFeatureAvailable(feature),
    orgLoaded: Boolean(org),
    allowWhenDisabled: options?.allowWhenDisabled,
  })
}
