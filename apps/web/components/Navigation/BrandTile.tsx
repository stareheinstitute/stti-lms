'use client'
import React from 'react'
import OrgSquareLogo, { hasOrgLogo } from '@components/Objects/Org/OrgSquareLogo'
import { cn } from '@/lib/utils'

/**
 * The square identity mark at the top of a dashboard menu: the organization's
 * logo, or the institute's crest without one. This is the screen's one crest.
 */
export default function BrandTile({ org, className }: { org: any; className?: string }) {
  const crest = <img src="/sttihub-crest.png" alt="STTI Hub" className="h-full w-full object-contain" />
  return (
    <span className={cn('flex h-8 w-8 shrink-0 items-center justify-center overflow-hidden rounded-md', className)}>
      {hasOrgLogo(org) ? (
        <OrgSquareLogo org={org} wideInsetClassName="p-0.5" fallback={crest} />
      ) : (
        crest
      )}
    </span>
  )
}
