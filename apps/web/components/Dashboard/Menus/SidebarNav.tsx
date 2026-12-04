'use client'
import React, { useState } from 'react'
import { usePathname } from 'next/navigation'
import { useTranslation } from 'react-i18next'
import { useOrg } from '@components/Contexts/OrgContext'
import { useLHSession } from '@components/Contexts/LHSessionContext'
import { usePlan } from '@components/Hooks/usePlan'
import NavBranch, { type BranchPage } from '@components/Navigation/NavBranch'
import NavRow from '@components/Navigation/NavRow'
import NavSection from '@components/Navigation/NavSection'
import CreateMenu from '@components/Navigation/CreateMenu'
import { useDashboardViewer } from '@components/Navigation/useDashboardViewer'
import { useLHAnalytics, AnalyticsEvent } from '@services/analytics'
import { buildDashboardNav, currentDestinationId, currentPageId, type NavDestination } from '@/lib/navigation/dashboardNav'
import { useRecentTeaching, type RecentItem } from './useRecentTeaching'

/** The pages listed under a destination, or nothing for a plain row. */
function usePagesFor(openId: string | null) {
  const org = useOrg() as any
  const session = useLHSession() as any
  const { t } = useTranslation()
  const { recentCourses, recentAssignments } = useRecentTeaching(org?.slug, session?.data?.tokens?.access_token, openId === 'assignments')
  const withRecent = (all: BranchPage, recent: RecentItem[]): BranchPage[] => [
    all,
    ...recent.map((item, index) => (index === 0 ? { ...item, heading: t('common.recent') } : item)),
  ]
  return (item: NavDestination): BranchPage[] | undefined => {
    if (item.id === 'courses') return withRecent({ id: 'all', href: item.href, label: t('common.all_courses') }, recentCourses)
    if (item.id === 'assignments') return withRecent({ id: 'all', href: item.href, label: t('common.all_assignments') }, recentAssignments)
    return item.pages?.map((page) => ({
      id: page.id,
      href: page.href,
      label: t(page.labelKey, { defaultValue: page.fallback }),
      requiresPlan: page.requiresPlan,
    }))
  }
}

/** The Create button and the grouped destinations. */
export default function SidebarNav({ collapsed, tooltipSide, noCourseYet }: {
  collapsed: boolean
  tooltipSide: 'left' | 'right'
  /** A new school's first stop is a course, so Manage stays in the background. */
  noCourseYet: boolean
}) {
  const { t } = useTranslation()
  const plan = usePlan()
  const pathname = usePathname() || ''
  const { track } = useLHAnalytics('dashboard')
  const viewer = useDashboardViewer()
  const sections = buildDashboardNav(viewer)
  const currentId = currentDestinationId(pathname, sections) ?? null
  // The section you are in is open. Opening another by hand lasts until you move
  // to a different destination.
  const [choice, setChoice] = useState<{ at: string | null; open: string | null }>({ at: currentId, open: currentId })
  const openId = choice.at === currentId ? choice.open : currentId
  const pagesFor = usePagesFor(openId)

  const row = (item: NavDestination) => {
    const label = t(item.labelKey, { defaultValue: item.fallback })
    const pages = pagesFor(item)
    const current = item.id === currentId
    if (!pages) {
      const tracked = item.id === 'home' || item.id === 'website'
      return (
        <NavRow key={item.id} href={item.href} Icon={item.Icon} label={label} collapsed={collapsed} current={current} tooltipSide={tooltipSide}
          onClick={tracked ? () => track(AnalyticsEvent.DashboardNavClicked, { section: item.id }) : undefined}
        />
      )
    }
    return (
      <NavBranch key={item.id} id={item.id} href={item.href} Icon={item.Icon} label={label} pages={pages} plan={plan}
        current={current} currentPage={current ? currentPageId(pathname, pages as any) : undefined}
        open={openId === item.id} onToggle={() => setChoice({ at: currentId, open: openId === item.id ? null : item.id })}
        collapsed={collapsed} tooltipSide={tooltipSide}
      />
    )
  }

  return (
    <>
      <div className="pb-2">
        <CreateMenu collapsed={collapsed} side={tooltipSide} canCreateCourse={viewer.canCreateCourse} canSeeUsers={viewer.canSeeUsers} />
      </div>
      {sections.map((section) => (
        <NavSection key={section.id} label={section.labelKey ? t(section.labelKey) : undefined} collapsed={collapsed} quiet={section.id === 'manage' && noCourseYet}>
          {section.items.map(row)}
        </NavSection>
      ))}
    </>
  )
}
