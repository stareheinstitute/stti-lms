'use client'
import React from 'react'
import OrgSquareLogo, { hasOrgLogo, OrgInitial } from '@components/Objects/Org/OrgSquareLogo'
import { isWhiteLabelPlan, planMeetsRequirement } from '@services/plans/plans'
import { usePlan } from '@components/Hooks/usePlan'
import { cn } from '@/lib/utils'

/**
 * The square identity mark at the top of a dashboard menu: the organization's
 * logo when it may use one, its initial on white-label plans without a logo,
 * and otherwise the institute's crest. This is the screen's one crest.
 */
export default function BrandTile({ org, className }: { org: any; className?: string }) {
  const plan = usePlan()
  const whiteLabel = isWhiteLabelPlan(plan)
  const crest = <img src="/sttihub-crest.png" alt="STTI Hub" className="h-full w-full object-contain" />
  const ownLogo = whiteLabel || (planMeetsRequirement(plan, 'standard') && hasOrgLogo(org))
  return (
    <span className={cn('flex h-8 w-8 shrink-0 items-center justify-center overflow-hidden rounded-md', className)}>
      {ownLogo ? (
        <OrgSquareLogo org={org} wideInsetClassName="p-0.5" fallback={whiteLabel ? <OrgInitial org={org} className="text-sm" /> : crest} />
      ) : (
        crest
      )}
    </span>
  )
}
