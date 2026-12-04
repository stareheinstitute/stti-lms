'use client'
import React, { useEffect, useRef, useState } from 'react'
import dynamic from 'next/dynamic'
import Link from 'next/link'
import { SidebarSimple } from '@phosphor-icons/react'
import { useTranslation } from 'react-i18next'
import { useOrg } from '@components/Contexts/OrgContext'
import { useLHSession } from '@components/Contexts/LHSessionContext'
import AdminAuthorization from '@components/Security/AdminAuthorization'
import CommandPaletteTrigger from '@components/Dashboard/CommandPalette/CommandPaletteTrigger'
import OnboardingSidebarBox from '@components/Dashboard/Onboarding/OnboardingSidebarBox'
import { useDashNavPrefetch } from '@components/Dashboard/Shared/useDashNavPrefetch'
import { useOnboarding } from '@components/Hooks/useOnboarding'
import BrandTile from '@components/Navigation/BrandTile'
import { NAV_FOCUS_RING, NAV_IDLE } from '@components/Navigation/NavRow'
import { TooltipProvider } from '@components/ui/tooltip'
import { cn } from '@/lib/utils'
import SidebarFooter from './SidebarFooter'
import SidebarNav from './SidebarNav'
import SidebarResizeHandle from './SidebarResizeHandle'
import { SIDEBAR_COLLAPSED_WIDTH, setSidebarPrefs, useSidebarPrefs } from './sidebarWidth'

// The dashboard bell; its dropdown loads on first open.
const NotificationBell = dynamic(() => import('@components/Notifications/NotificationBell'), { ssr: false })

function DashLeftMenu() {
  const org = useOrg() as any
  const session = useLHSession() as any
  const { t, i18n } = useTranslation()
  // Width and collapsed state live in a small per-browser store; the server
  // renders the defaults and the stored values apply on the client.
  const sidebarPrefs = useSidebarPrefs()
  const isCollapsed = sidebarPrefs.collapsed
  const navRef = useRef<HTMLElement>(null)
  const [resizing, setResizing] = useState(false)
  // No width animation for the first frame, so a stored width doesn't slide
  // in from the default on load.
  const [animateWidth, setAnimateWidth] = useState(false)
  useEffect(() => {
    const id = requestAnimationFrame(() => setAnimateWidth(true))
    return () => cancelAnimationFrame(id)
  }, [])
  // Onboarding takes over the search slot until setup is complete / dismissed.
  const onboarding = useOnboarding()
  const showOnboarding =
    !isCollapsed && onboarding.welcomeSeen && !onboarding.dismissed && !onboarding.allCompleted
  const noCourseYet = onboarding.loaded && onboarding.steps.some((s) => s.id === 'create_course' && !s.completed)
  // Hover/focus on any link below warms its page and data before the click.
  const navPrefetch = useDashNavPrefetch()

  if (!org || !session) return null
  // Collapsed-rail tooltips and menus open toward the content.
  const tooltipSide = i18n.dir?.(i18n.language) === 'rtl' ? 'left' : 'right'
  const headerButton = cn('shrink-0 rounded-lg p-1.5 transition-colors', NAV_IDLE, NAV_FOCUS_RING)

  return (
    <TooltipProvider delayDuration={0}>
      <nav
        {...navPrefetch}
        ref={navRef}
        aria-label={t('dashboard.nav.sidebar_navigation')}
        style={{ width: isCollapsed ? SIDEBAR_COLLAPSED_WIDTH : sidebarPrefs.width }}
        className={cn(
          'lh-dash-sidebar sticky top-0 z-overlay flex h-screen shrink-0 flex-col border-e border-neutral-200 bg-white text-neutral-900',
          animateWidth && !resizing && 'transition-[width] duration-200 ease-lh-out'
        )}
      >
        {/* Clips labels while the width animates; the resize handle sits outside it. */}
        <div className="flex min-h-0 w-full flex-1 flex-col overflow-hidden">
          <div className={cn('relative flex h-14 shrink-0 items-center gap-1', isCollapsed ? 'justify-center px-2' : 'pe-2 ps-2.5')}>
            <Link href="/" className={cn('flex min-w-0 items-center rounded-lg p-1 transition-colors hover:bg-neutral-100', NAV_FOCUS_RING, !isCollapsed && 'flex-1 gap-2.5')}>
              <BrandTile org={org} />
              {!isCollapsed && <span className="truncate text-sm font-semibold">{org.name}</span>}
            </Link>
            {!isCollapsed && (
              <>
                {/* Needs-attention notifications (admin audience). */}
                <NotificationBell audience="admin" side={tooltipSide} align="start" iconSize={18} iconWeight="regular" badgeRing="ring-white" badgeClass="-top-1 -end-1" escape="nav" tooltipSide={tooltipSide} className={headerButton} />
                <button type="button" aria-label={t('dashboard.nav.collapse_sidebar')} onClick={() => setSidebarPrefs({ collapsed: true })} className={headerButton}>
                  <SidebarSimple size={18} data-dir-flip="" />
                </button>
              </>
            )}
            {/* Setup progress runs along the header's bottom edge. */}
            {showOnboarding && (
              <div className="absolute inset-x-0 -bottom-px h-0.5 bg-neutral-200">
                <div className="h-full bg-[var(--stti-cobalt)] transition-[width] duration-500 ease-lh-out" style={{ width: `${Math.max(onboarding.progress * 100, 6)}%` }} />
              </div>
            )}
          </div>

          <div className={cn('shrink-0 py-2', isCollapsed ? 'px-2' : 'px-3')}>
            {showOnboarding ? <OnboardingSidebarBox /> : <CommandPaletteTrigger isCollapsed={isCollapsed} />}
          </div>

          {/* No `overscroll-contain`: it stops the wheel from scrolling the page
              over the sidebar even when the list fits. */}
          <div className={cn('min-h-0 flex-1 overflow-y-auto pb-3', isCollapsed ? 'px-2' : 'px-2.5')}>
            <AdminAuthorization authorizationMode="component">
              <SidebarNav collapsed={isCollapsed} tooltipSide={tooltipSide} noCourseYet={noCourseYet} />
            </AdminAuthorization>
          </div>

          <SidebarFooter orgSlug={org.slug} user={session?.data?.user} collapsed={isCollapsed} tooltipSide={tooltipSide} onExpand={() => setSidebarPrefs({ collapsed: false })} />
        </div>

        <SidebarResizeHandle navRef={navRef} prefs={sidebarPrefs} onDraggingChange={setResizing} />
      </nav>
    </TooltipProvider>
  )
}

export default DashLeftMenu
