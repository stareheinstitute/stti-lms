'use client'
import React, { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import { usePathname } from 'next/navigation'
import { DotsNine } from '@phosphor-icons/react'
import { useTranslation } from 'react-i18next'
import { useOrg } from '@components/Contexts/OrgContext'
import { useLHSession } from '@components/Contexts/LHSessionContext'
import { useDashNavPrefetch } from '@components/Dashboard/Shared/useDashNavPrefetch'
import { useUnreadCount } from '@components/Notifications/useUnreadCount'
import BottomTabs, { type BottomTab } from '@components/Navigation/BottomTabs'
import { useDashboardViewer } from '@components/Navigation/useDashboardViewer'
import { buildDashboardNav, currentDestinationId } from '@/lib/navigation/dashboardNav'
import DashMoreSheet from './DashMoreSheet'

/** The destinations admins live in get a tab; the rest sit in the "More" sheet. */
const TAB_IDS = ['home', 'courses', 'assignments', 'users']

/** Dashboard navigation below lg: a bottom tab bar and its "More" sheet. */
function DashMobileMenu() {
  const org = useOrg() as any
  const session = useLHSession() as any
  const { t } = useTranslation()
  const pathname = usePathname() || ''
  const viewer = useDashboardViewer()
  const unread = useUnreadCount('admin')
  const [moreOpen, setMoreOpen] = useState(false)
  const [mounted, setMounted] = useState(false)
  // Touch/focus on any link warms its page and data before the tap lands.
  const navPrefetch = useDashNavPrefetch()

  useEffect(() => { setMounted(true) }, [])

  // Publish the bar's height (styles/mobile-dashboard.css) so pages, toasts
  // and sticky footers can sit above it.
  useEffect(() => {
    document.documentElement.classList.add('lh-has-dash-tabbar')
    return () => document.documentElement.classList.remove('lh-has-dash-tabbar')
  }, [])

  // Navigating from anywhere in the sheet (the Create menu too) closes it.
  const [lastPath, setLastPath] = useState(pathname)
  if (lastPath !== pathname) {
    setLastPath(pathname)
    setMoreOpen(false)
  }

  if (!org || !session || !mounted) return null

  const sections = buildDashboardNav(viewer)
  const currentId = currentDestinationId(pathname, sections)
  const destinations = sections.flatMap((section) => section.items)
  const inTabs = destinations.filter((item) => TAB_IDS.includes(item.id))
  const inSheet = sections
    .map((section) => ({ ...section, items: section.items.filter((item) => !TAB_IDS.includes(item.id)) }))
    .filter((section) => section.items.length > 0)

  const tabs: BottomTab[] = [
    ...inTabs.map((item) => ({
      key: item.id,
      label: t(item.labelKey),
      Icon: item.Icon,
      href: item.href,
      prefetch: true,
      active: item.id === currentId,
    })),
    {
      key: 'more',
      label: t('common.more'),
      Icon: DotsNine,
      onClick: () => setMoreOpen(true),
      active: moreOpen || (!!currentId && !TAB_IDS.includes(currentId)),
      dot: unread > 0,
    },
  ]

  return createPortal(
    <>
      <BottomTabs {...navPrefetch} aria-label={t('dashboard.nav.mobile_navigation')} className="lh-dash-tabbar" tabs={tabs} />
      <DashMoreSheet
        open={moreOpen}
        onClose={() => setMoreOpen(false)}
        org={org}
        user={session?.data?.user}
        sections={inSheet}
        currentId={currentId}
        unread={unread}
        viewer={viewer}
      />
    </>,
    document.body
  )
}

export default DashMobileMenu
