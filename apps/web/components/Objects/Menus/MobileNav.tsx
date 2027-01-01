'use client'
import React, { useEffect, useState } from 'react'
import { useDashNavPrefetch } from '@components/Dashboard/Shared/useDashNavPrefetch'
import { isClientRenderedLearnerRoute } from '@/lib/query/learnerQueries'
import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { useTranslation } from 'react-i18next'
import {
  House,
  Books,
  MagnifyingGlass,
  ChartLineUp,
  DotsNine,
  SignIn,
  CalendarDots,
  ChatsCircle,
  User,
  ShoppingBag,
  ListChecks,
  Moon,
  Sun,
  Book,
  SignOut,
  CaretRight,
  SquaresFour,
  UsersThree,
} from '@/lib/icons'
import { Dialog, DialogContent, DialogTitle } from '@components/ui/dialog'
import UserAvatar from '@components/Objects/UserAvatar'
import { useLHSession } from '@components/Contexts/LHSessionContext'
import { useOrg } from '@components/Contexts/OrgContext'
import { signOut } from '@components/Contexts/AuthContext'
import useAdminStatus from '@components/Hooks/useAdminStatus'
import { useMessaging, useMessagingEnabled } from '@components/Messaging/MessagingProvider'
import { useSiteCommandPalette } from '@components/Objects/Search/SiteCommandPaletteContext'
import { getUriWithOrg } from '@services/config/config'
import { isFeatureAvailable } from '@services/features/availability'
import { useColorScheme } from '@components/Contexts/ColorSchemeContext'
import { DASHBOARD_MENU_ITEMS, DashboardMenuItem } from '@/lib/dashboard-menu-items'
import { useMenuGroups } from '@components/Pages/Groups/GroupMenuItems'
import { useLHAnalytics, AnalyticsEvent } from '@services/analytics'
import { HELP_LINKS } from '@/lib/navigation/helpLinks'
import { useOrgMenuItems } from './OrgMenuLinks'
import { isCurrentLearnerPage, pagePath } from '@/lib/navigation/learnerPath'
import ContinueButton from '@components/Navigation/ContinueButton'
import BottomTabs, { type BottomTab } from '@components/Navigation/BottomTabs'
import { LanguageRows, SheetGroup, SheetRow } from '@components/Navigation/MenuSheet'

/** Fired by the header avatar to open the More sheet from outside the tab bar. */
export const OPEN_MOBILE_MORE_EVENT = 'lh:open-mobile-more'

/**
 * Pages that draw their own bottom chrome (the course reader's activity bar,
 * full-bleed chat) or need every pixel (live rooms). The tab bar steps aside.
 */
function hidesTabBar(pathname: string) {
  return (
    pathname.includes('/activity/') ||
    pathname.includes('/messages') ||
    /\/live\/[^/]+\/room/.test(pathname)
  )
}

/**
 * Phone and tablet navigation: a bottom tab bar in the iOS/Android idiom, with
 * the rest of the org menu, the account and admin entries in a "More" sheet.
 * Desktop keeps the header links; this renders nothing from lg up.
 */
export function MobileTabBar({ orgslug, primaryColor = '' }: { orgslug: string; primaryColor?: string }) {
  const { t } = useTranslation()
  const pathname = usePathname() || '/'
  const session = useLHSession() as any
  const { setOpen: openSearch } = useSiteCommandPalette()
  const menuItems = useOrgMenuItems(orgslug)
  const [moreOpen, setMoreOpen] = useState(false)
  // A touch on a tab warms its page (and the data it reads first).
  const navPrefetch = useDashNavPrefetch('learner')
  const path = pagePath(pathname)
  const hidden = hidesTabBar(pathname)
  const isAuthenticated = session?.status === 'authenticated'

  // Publish the bar's height to the page (styles/mobile.css) while it shows.
  useEffect(() => {
    if (hidden) return
    document.documentElement.classList.add('lh-has-tabbar')
    return () => document.documentElement.classList.remove('lh-has-tabbar')
  }, [hidden])

  useEffect(() => {
    const open = () => setMoreOpen(true)
    window.addEventListener(OPEN_MOBILE_MORE_EVENT, open)
    return () => window.removeEventListener(OPEN_MOBILE_MORE_EVENT, open)
  }, [])

  // Close the sheet whenever a link in it navigates (adjusting state during
  // render, React's recommended alternative to an effect for this).
  const [lastPath, setLastPath] = useState(pathname)
  if (lastPath !== pathname) {
    setLastPath(pathname)
    setMoreOpen(false)
  }

  // Second tab is the org's own first section (usually Courses).
  const primary = menuItems.find((i) => !i.external) ?? null
  const sheet = (
    <MobileMoreSheet open={moreOpen} onOpenChange={setMoreOpen} orgslug={orgslug} skipKey={hidden ? undefined : primary?.key} />
  )

  // The header avatar can still open the sheet where the bar steps aside.
  if (hidden) return sheet

  const tabs: BottomTab[] = [
    { key: 'home', label: t('common.home'), Icon: House, href: getUriWithOrg(orgslug, '/'), active: path === '/' },
    ...(primary
      ? [{ key: primary.key, label: primary.label, Icon: primary.Icon ?? Books, href: primary.href, active: isCurrentLearnerPage(path, primary.href) }]
      : []),
    { key: 'search', label: t('common.search'), Icon: MagnifyingGlass, onClick: () => openSearch(true), active: path.startsWith('/search') },
    isAuthenticated
      ? { key: 'trail', label: t('courses.progress'), Icon: ChartLineUp, href: getUriWithOrg(orgslug, '/trail'), active: path.startsWith('/trail') }
      : { key: 'login', label: t('auth.login'), Icon: SignIn, href: getUriWithOrg(orgslug, '/login'), active: path.startsWith('/login') },
    { key: 'more', label: t('common.more'), Icon: DotsNine, onClick: () => setMoreOpen(true), active: moreOpen },
  ]

  return (
    <>
      <BottomTabs
        {...navPrefetch}
        aria-label={t('mobile_nav.tabs', { defaultValue: 'Main' })}
        className="lg:hidden"
        accent={primaryColor}
        tabs={tabs.map((tab) => ({ ...tab, prefetch: tab.href && isClientRenderedLearnerRoute(tab.href) ? true : undefined }))}
      />
      {sheet}
    </>
  )
}

function MobileMoreSheet({
  open,
  onOpenChange,
  orgslug,
  skipKey,
}: {
  open: boolean
  onOpenChange: (_open: boolean) => void
  orgslug: string
  skipKey?: string
}) {
  const { t } = useTranslation()
  const { colorScheme, toggleColorScheme } = useColorScheme()
  const menuGroups = useMenuGroups()
  const session = useLHSession() as any
  const org = useOrg() as any
  const { rights } = useAdminStatus()
  const { track } = useLHAnalytics()
  const messagingEnabled = useMessagingEnabled()
  const { unreadTotal } = useMessaging()
  const menuItems = useOrgMenuItems(orgslug).filter((i) => i.key !== skipKey)

  const isAuthenticated = session?.status === 'authenticated'
  const user = session?.data?.user
  const config = org?.config?.config
  const rf = config?.resolved_features
  const isAdmin = isAuthenticated && rights?.dashboard?.action_access
  const dashboardItems = DASHBOARD_MENU_ITEMS.filter((item: DashboardMenuItem) => {
    if (item.available && !item.available()) return false
    if (!item.featureKey) return true
    if (rf?.[item.featureKey]) return rf[item.featureKey].enabled
    return isFeatureAvailable(item.featureKey)
  })

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="lg:hidden flex flex-col p-0 bg-white md:max-h-[85vh] md:w-[420px] [&>button:last-child]:hidden">
        <DialogTitle className="sr-only">{t('common.more')}</DialogTitle>
        <div className="flex-1 overflow-y-auto overscroll-contain pt-7 pb-4 space-y-5">
          {/* Who's signed in */}
          {isAuthenticated ? (
            <Link
              href={getUriWithOrg(orgslug, `/user/${user?.username}`)}
              className="lh-press mx-3 flex items-center gap-3 rounded-2xl bg-neutral-50 p-3 ring-1 ring-black/[0.04]"
            >
              <UserAvatar border="border-2" rounded="rounded-full" width={44} />
              <div className="min-w-0 flex-1">
                <p className="truncate text-base font-semibold text-neutral-900">
                  {user?.first_name || user?.last_name
                    ? `${user?.first_name ?? ''} ${user?.last_name ?? ''}`.trim()
                    : user?.username}
                </p>
                <p className="truncate text-sm text-neutral-500">{user?.email}</p>
              </div>
              <CaretRight size={14} weight="bold" className="text-neutral-300 rtl:rotate-180" />
            </Link>
          ) : (
            <div className="mx-3 grid grid-cols-2 gap-2">
              <Link
                href={getUriWithOrg(orgslug, '/login')}
                className="lh-press flex h-12 items-center justify-center rounded-xl bg-neutral-100 text-[15px] font-semibold text-neutral-900"
              >
                {t('auth.login')}
              </Link>
              <Link
                href={getUriWithOrg(orgslug, '/signup')}
                className="lh-press flex h-12 items-center justify-center rounded-xl bg-neutral-900 text-[15px] font-semibold text-white"
              >
                {t('auth.sign_up')}
              </Link>
            </div>
          )}

          {isAuthenticated && <ContinueButton orgslug={orgslug} className="mx-3 h-12 justify-center text-[15px]" />}

          {menuItems.length > 0 && (
            <SheetGroup title={t('mobile_nav.explore', { defaultValue: 'Explore' })}>
              {menuItems.map((it) => (
                <SheetRow key={it.key} href={it.href} external={it.external} Icon={it.Icon} label={it.label} />
              ))}
            </SheetGroup>
          )}

          {isAuthenticated && (
            <SheetGroup title={t('mobile_nav.you', { defaultValue: 'You' })}>
              {messagingEnabled && (
                <SheetRow
                  href={getUriWithOrg(orgslug, '/messages')}
                  Icon={ChatsCircle}
                  label={t('mobile_nav.messages', { defaultValue: 'Messages' })}
                  trailing={
                    unreadTotal > 0 ? (
                      <span className="min-w-[22px] h-[22px] px-1.5 rounded-full bg-red-500 text-white text-xs font-bold leading-[22px] text-center tabular-nums">
                        {unreadTotal > 99 ? '99+' : unreadTotal}
                      </span>
                    ) : undefined
                  }
                />
              )}
              <SheetRow href={getUriWithOrg(orgslug, '/calendar')} Icon={CalendarDots} label={t('calendar.title')} />
              {menuGroups.any && <SheetRow href={getUriWithOrg(orgslug, '/groups')} Icon={UsersThree} label={t('groups.menu.title')} />}
              <SheetRow href={getUriWithOrg(orgslug, '/attendance')} Icon={ListChecks} label={t('attendance_area.mine_title')} />
              <SheetRow href={getUriWithOrg(orgslug, '/graduation')} Icon={ListChecks} label={t('graduation.title', 'Graduation')} />
              <SheetRow href={getUriWithOrg(orgslug, '/progress')} Icon={ListChecks} label={t('insight.progress.title', 'My progress')} />
              <SheetRow href={getUriWithOrg(orgslug, '/support')} Icon={ListChecks} label={t('support.title', 'Help and support')} />
              <SheetRow href={getUriWithOrg(orgslug, '/account/purchases')} Icon={ShoppingBag} label={t('account.purchases')} />
              <SheetRow href={getUriWithOrg(orgslug, '/account/general')} Icon={User} label={t('user.user_settings')} />
            </SheetGroup>
          )}

          {isAdmin && (
            <SheetGroup title={t('common.dashboard')}>
              {dashboardItems.map((item) => (
                <SheetRow
                  key={item.id}
                  href={item.href}
                  Icon={item.id === 'home' ? SquaresFour : item.icon}
                  label={item.id === 'home' ? t('common.dashboard') : t(item.labelKey)}
                  onClick={() => track(AnalyticsEvent.DashboardEntered, { source: 'mobile_more_sheet' })}
                />
              ))}
            </SheetGroup>
          )}

          <SheetGroup>
            <SheetRow
              onClick={toggleColorScheme}
              Icon={colorScheme === 'dark' ? Sun : Moon}
              label={colorScheme === 'dark' ? t('common.switch_to_light') : t('common.switch_to_dark')}
            />
            <LanguageRows />
            {isAdmin && HELP_LINKS.filter((link) => link.id === 'documentation').map((link) => (
              <SheetRow key={link.id} href={link.href} external Icon={Book} label={t(link.labelKey)} />
            ))}
            {isAuthenticated && (
              <SheetRow
                onClick={() => {
                  track(AnalyticsEvent.LogoutClicked, { source: 'mobile_more_sheet' })
                  signOut({ callbackUrl: '/' })
                }}
                Icon={SignOut}
                label={t('common.sign_out')}
                tone="danger"
              />
            )}
          </SheetGroup>
        </div>
      </DialogContent>
    </Dialog>
  )
}
