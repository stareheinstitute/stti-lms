'use client'

import React from 'react'
import { useTranslation } from 'react-i18next'

import { useResolvedFeature } from '@components/Hooks/useResolvedFeature'
import {
  FEATURE_METADATA,
  FeatureKey,
  getFeatureMeta,
} from '@services/features/featureMetadata'
import useAdminStatus from '@components/Hooks/useAdminStatus'
import {
  FEATURES_SETTINGS_HREF,
  OPTIONAL_FEATURES,
} from '@services/features/optionalFeatures'
import type { DisabledBy } from '@lib/features/gateReason'
import Link from 'next/link'

export interface FeatureGateProps {
  /** Feature key (drives icon and copy; see featureMetadata.ts). */
  feature: FeatureKey
  /** Accepted from existing callers; the settings link resolves the org itself. */
  orgslug?: string
  /**
   * Picks the wording of the turned-off card.
   * - 'dashboard': admin context, copy addressed to someone who can flip the
   *   toggle back on; org admins get a link to the Features settings.
   * - 'public': learner-facing context, plain "not available" message.
   */
  context?: 'dashboard' | 'public'
  /**
   * Escape hatch for a surface that HOSTS the toggle controlling this very
   * feature: without it, turning the feature off unmounts its own switch and
   * the admin is locked out with no way back.
   */
  allowWhenDisabled?: boolean
  /** Content rendered when the feature is on. */
  children: React.ReactNode
}

/**
 * Unified feature gate. Reads resolved_features for the given feature, then
 * renders children when it is on, and otherwise a card saying it is turned off
 * (with a link to the Features settings for admins) or not available.
 */
export default function FeatureGate({
  feature,
  context = 'dashboard',
  allowWhenDisabled = false,
  children,
}: FeatureGateProps) {
  const { t } = useTranslation()
  const state = useResolvedFeature(feature, { allowWhenDisabled })

  if (!state.reason) {
    return <>{children}</>
  }

  const turnedOff = state.reason === 'disabled'
  return (
    <DisabledCard
      feature={feature}
      context={turnedOff ? context : 'public'}
      disabledBy={turnedOff ? state.disabledBy : undefined}
      t={t}
    />
  )
}

const isOptionalFeature = (feature: FeatureKey) =>
  OPTIONAL_FEATURES.some((f) => f.key === feature)

function DisabledCard({
  feature,
  context,
  disabledBy,
  t,
}: {
  feature: FeatureKey
  context: 'dashboard' | 'public'
  disabledBy?: DisabledBy
  t: ReturnType<typeof useTranslation>['t']
}) {
  const { canManageOrg } = useAdminStatus()
  // The platform kill switch is not the org's to undo, so no settings link.
  const byPlatform = disabledBy === 'platform'
  const showSettingsLink =
    context === 'dashboard' && canManageOrg && !byPlatform && isOptionalFeature(feature)
  const meta = getFeatureMeta(feature)
  const Icon = meta.Icon
  const featureDisplayName = t(
    `common.features.disabled.names.${feature}`,
    t(meta.titleKey)
  )

  return (
    <GateShell feature={feature}>
      <GateCard gradient="from-gray-50/80">
        <IconBubble>
          <Icon size={32} weight="duotone" className="text-gray-500" />
        </IconBubble>

        <h2 className="text-lg font-semibold text-gray-800 mb-2">
          {context === 'public'
            ? t('common.features.disabled.public.title', { feature: featureDisplayName })
            : t('common.features.disabled.dashboard.title', { feature: featureDisplayName })}
        </h2>

        <p className="text-gray-500 text-sm mb-6 max-w-sm leading-relaxed">
          {context === 'public'
            ? t('common.features.disabled.public.description')
            : byPlatform
              ? t('common.features.disabled.platform.description')
              : t('common.features.disabled.dashboard.description')}
        </p>

        {showSettingsLink ? (
          <Link
            href={FEATURES_SETTINGS_HREF}
            className="bg-white text-gray-700 px-6 py-2.5 rounded-lg text-sm font-semibold hover:bg-gray-50 transition-colors nice-shadow"
          >
            {t('common.features.disabled.enable_feature')}
          </Link>
        ) : (
          <div className="bg-gray-100 text-gray-600 px-4 py-2 rounded-lg text-sm font-medium">
            {t('common.features.disabled.status')}
          </div>
        )}
      </GateCard>
    </GateShell>
  )
}

function GateShell({
  children,
  feature,
}: {
  children: React.ReactNode
  feature: FeatureKey
}) {
  // Fill the rest of the viewport below wherever the gate starts (under a
  // page header or straight below the top), so the card sits centred in what
  // is visible instead of hugging the top.
  const ref = React.useRef<HTMLDivElement>(null)
  const [minHeight, setMinHeight] = React.useState<number | null>(null)
  React.useLayoutEffect(() => {
    const measure = () => {
      const el = ref.current
      if (!el) return
      const top = el.getBoundingClientRect().top + window.scrollY
      setMinHeight(Math.max(320, Math.round(window.innerHeight - top)))
    }
    measure()
    window.addEventListener('resize', measure)
    return () => window.removeEventListener('resize', measure)
  }, [])
  return (
    <div
      ref={ref}
      data-feature-gate="disabled"
      data-feature={feature}
      style={minHeight ? { minHeight } : undefined}
      className="flex items-center justify-center min-h-[60vh] w-full p-4 sm:p-6 bg-[#f8f8f8]"
    >
      <div className="w-full max-w-lg">{children}</div>
    </div>
  )
}

function GateCard({
  gradient,
  children,
}: {
  gradient: string
  children: React.ReactNode
}) {
  return (
    <div className="bg-white rounded-xl nice-shadow overflow-hidden">
      <div className={`flex flex-col items-center justify-center py-14 px-6 text-center bg-gradient-to-b ${gradient} via-white to-white`}>
        {children}
      </div>
    </div>
  )
}

function IconBubble({ children }: { children: React.ReactNode }) {
  return (
    <div className="bg-white p-4 rounded-xl nice-shadow mb-6 inline-flex">
      {children}
    </div>
  )
}

// Re-export so callers can type-check the feature prop.
export type { FeatureKey }
export { FEATURE_METADATA }
