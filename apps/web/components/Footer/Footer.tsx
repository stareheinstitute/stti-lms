'use client'

import React from 'react'
import dynamic from 'next/dynamic'
// Client-only (it renders nothing and injects in an effect) and it brings the
// HTML sanitizer, so it loads after the page rather than in its first download.
const OrgScripts = dynamic(() => import('@/components/OrgScripts/OrgScripts'), { ssr: false })
import { usePathname } from 'next/navigation'

const Footer: React.FC = () => {
  const pathname = usePathname()
  // App/dashboard pages live under `/dash`; the older `/dashboard` prefix is
  // matched too, to be safe.
  const isDashboard = /(?:^|\/)dash(?:board)?(?:\/|$)/.test(pathname || '')

  // Don't run scripts in dashboard pages
  if (isDashboard) {
    return null
  }

  return <OrgScripts />
}

export default Footer
