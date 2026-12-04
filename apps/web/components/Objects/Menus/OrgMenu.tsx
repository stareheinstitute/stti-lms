'use client'
import React, { useState } from 'react'
import dynamic from 'next/dynamic'
import Image from 'next/image'
import { useDashNavPrefetch } from '@components/Dashboard/Shared/useDashNavPrefetch'
import Link from 'next/link'
import { getUriWithOrg } from '@services/config/config'
import { HeaderProfileBox } from '@components/Security/HeaderProfileBox'
import MenuLinks from './OrgMenuLinks'
import { MobileTabBar, OPEN_MOBILE_MORE_EVENT } from './MobileNav'
import UserAvatar from '@components/Objects/UserAvatar'
import { getOrgLogoMediaDirectory } from '@services/media/media'
import { useLHSession } from '@components/Contexts/LHSessionContext'
import { useOrg } from '@components/Contexts/OrgContext'
import { SearchTrigger } from '@components/Objects/Search/SearchTrigger'
import { usePathname } from 'next/navigation'
import { useMediaQuery } from 'usehooks-ts'
import { useTranslation } from 'react-i18next'
import useAdminStatus from '@components/Hooks/useAdminStatus'
import {
  SquaresFour,
  CaretDown,
  CalendarDots,
} from '@phosphor-icons/react'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@components/ui/dropdown-menu"
import { DASHBOARD_MENU_ITEMS, DashboardMenuItem } from '@/lib/dashboard-menu-items'
import { isFeatureAvailable } from '@services/plans/plans'
import { getMenuColorClasses } from '@services/utils/ts/colorUtils'
import { ensureContrast, resolveAccent, resolveHeader } from '@/lib/theme/orgTheme'
import { useOrgTheme } from '@/lib/theme/useOrgTheme'
import AuthenticatedClientElement from '@components/Security/AuthenticatedClientElement'
import { useJoinBannerVisible, JOIN_BANNER_HEIGHT } from '@components/Objects/Banners/OrgJoinBanner'
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from '@components/ui/tooltip'
import { useLHAnalytics, AnalyticsEvent } from '@services/analytics'
import { Keys } from '@components/Objects/Shortcuts/Kbd'
import { isWhiteLabelPlan } from '@services/plans/plans'
import { usePlan } from '@components/Hooks/usePlan'
import { useFocusPref } from '@components/Pages/Activity/focusModePref'
import ContinueButton from '@components/Navigation/ContinueButton'

// The notification bell (signed-in only); its dropdown loads on first open.
const NotificationBell = dynamic(() => import('@components/Notifications/NotificationBell'), { ssr: false })

export const OrgMenu = (props: any) => {
  const orgslug = props.orgslug
  const session = useLHSession() as any;
  const _access_token = session?.data?.tokens?.access_token;
  const org = useOrg() as any;
  const isPhone = useMediaQuery('(max-width: 767px)')
  // One bell at a time: the header's below lg is the phone bar.
  const isDesktop = useMediaQuery('(min-width: 1024px)')
  const isFocusMode = useFocusPref(isPhone)
  const pathname = usePathname()
  const { t } = useTranslation()
  const { rights } = useAdminStatus()
  const [logoBroken, setLogoBroken] = useState(false)
  const { isVisible: isJoinBannerVisible } = useJoinBannerVisible()
  const { track } = useLHAnalytics()



  const topOffset = isJoinBannerVisible ? JOIN_BANNER_HEIGHT : 0

  const config = org?.config?.config
  // Header background from the org theme: the brand color, white, dark or
  // glass. '' is the default white bar; every header control derives its
  // colors from this one value.
  const theme = useOrgTheme()
  const header = resolveHeader(theme)
  const primaryColor = header.color
  const colors = getMenuColorClasses(primaryColor)
  // The phone tab bar is white: a pale accent is darkened until it reads.
  const tabAccentRaw = resolveAccent(theme) || theme.color
  const tabAccent = tabAccentRaw ? ensureContrast(tabAccentRaw, '#ffffff', 3) : ''
  const whiteLabel = isWhiteLabelPlan(usePlan())

  // Filter dashboard menu items by resolved_features from API
  const rf = config?.resolved_features
  const visibleDashboardItems = DASHBOARD_MENU_ITEMS.filter((item: DashboardMenuItem) => {
    if (item.available && !item.available()) return false
    if (!item.featureKey) return true
    if (rf?.[item.featureKey]) return rf[item.featureKey].enabled
    return isFeatureAvailable(item.featureKey)
  })

  // Hover/focus on a header link warms its page (and the data it reads first).
  const navPrefetch = useDashNavPrefetch('learner')

  // Focus mode takes the whole screen on an activity page (not the course-end
  // screen, which has no focus layout), so the header steps aside.
  if (pathname?.includes('/activity/') && !pathname.endsWith('/activity/end') && isFocusMode) {
    return null;
  }

  return (
    <>
      <div aria-hidden className="h-[60px]" style={{ marginTop: topOffset }} />
      <nav
        {...navPrefetch}
        aria-label={t('dashboard.nav.top_navigation')}
        className={`fixed start-0 end-0 h-[60px] ${!primaryColor ? (header.glass ? 'backdrop-blur-lg bg-white/70 border-b border-black/5' : 'bg-white border-b border-neutral-200') : ''}`}
        style={{
          zIndex: 'var(--z-nav)',
          backgroundColor: primaryColor || undefined,
          top: topOffset
        }}
      >
        <div className="lh-header-inner flex items-center justify-between w-full max-w-(--breakpoint-2xl) mx-auto px-4 sm:px-6 lg:px-8 h-full">
          <div className="flex min-w-0 flex-1 items-center gap-3">
            <div className="logo flex shrink-0">
              <Link href={getUriWithOrg(orgslug, '/')} prefetch className="shrink-0">
                <div className="flex w-auto h-9 rounded-md items-center m-auto py-1 justify-center">
                  {org?.logo_image && !logoBroken ? (
                    <img
                      src={`${getOrgLogoMediaDirectory(org.org_uuid, org?.logo_image)}`}
                      alt={org?.name || 'Logo'}
                      // A logo file that fails to load falls back to the
                      // STTI Hub logo, not the generic image placeholder.
                      data-no-image-fallback=""
                      onError={() => setLogoBroken(true)}
                      className="h-full w-auto max-w-[150px] lg:max-w-[180px] shrink-0 object-contain rounded-md"
                    />
                  ) : !whiteLabel ? (
                    <SttiHubLogo logoFilter={colors.logoFilter} />
                  ) : (
                    <span className={`text-lg font-bold truncate max-w-[200px] ${colors.text}`}>{org?.name}</span>
                  )}
                </div>
              </Link>
            </div>
            <div className="hidden min-w-0 flex-1 lg:flex">
              <MenuLinks orgslug={orgslug} primaryColor={primaryColor} />
            </div>
          </div>

          {/* The search trigger sizes itself to its slot: an icon, a short label or the full field. */}
          <div className="lh-header-search hidden w-12 shrink-0 justify-end px-1.5 lg:flex xl:w-52 min-[1780px]:w-72">
            <SearchTrigger className="w-full" primaryColor={primaryColor} />
          </div>

          <div className="flex items-center space-x-2">
            <div className="hidden lg:flex">
              <AuthenticatedClientElement checkMethod="authentication">
                <ContinueButton orgslug={orgslug} />
              </AuthenticatedClientElement>
            </div>
            {/* Calendar */}
            <AuthenticatedClientElement checkMethod="authentication">
              <div className="hidden lg:flex">
                <TooltipProvider delayDuration={0}>
                  <Tooltip>
                    <TooltipTrigger asChild>
                      <Link
                        href={getUriWithOrg(orgslug, '/calendar')}
                        className={`p-2 rounded-lg transition-colors ${colors.iconBtn}`}
                        aria-label={t('calendar.title')}
                      >
                        <CalendarDots size={20} />
                      </Link>
                    </TooltipTrigger>
                    <TooltipContent side="bottom" className="flex items-center gap-2 text-xs">
                      {t('calendar.title')}
                      <Keys keys="g e" />
                    </TooltipContent>
                  </Tooltip>
                </TooltipProvider>
              </div>
            </AuthenticatedClientElement>
            {/* Inbox: notifications and messages behind one button, one badge */}
            <AuthenticatedClientElement checkMethod="authentication">
              <div className="hidden lg:flex">
                {isDesktop && (
                  <NotificationBell
                    audience="personal"
                    withMessages
                    className={`p-2 rounded-lg transition-colors ${colors.iconBtn}`}
                  />
                )}
              </div>
            </AuthenticatedClientElement>
            {/* Admin tools sit in their own group, apart from the learner's pages */}
            {session?.status === 'authenticated' && rights?.dashboard?.action_access && (
              <span aria-hidden className={`hidden lg:block w-px h-5 mx-1.5 bg-current opacity-15 ${colors.text}`} />
            )}
            {/* Dashboard menu - only for people who can open it */}
            {session?.status === 'authenticated' && rights?.dashboard?.action_access && (
              <div className="hidden lg:flex">
                <DropdownMenu>
                  <DropdownMenuTrigger asChild>
                    <button type="button" className={`flex h-9 items-center gap-1.5 rounded-lg px-2.5 text-sm font-semibold transition-colors ${colors.iconBtn}`}>
                      <SquaresFour size={18} aria-hidden />
                      <span>{t('common.dashboard')}</span>
                      <CaretDown size={12} weight="bold" aria-hidden />
                    </button>
                  </DropdownMenuTrigger>
                  <DropdownMenuContent align="end" className="w-56">
                    <DropdownMenuLabel className="flex items-center gap-2">
                      <SquaresFour size={16} weight="fill" />
                      <span>{t('common.dashboard')}</span>
                    </DropdownMenuLabel>
                    <DropdownMenuSeparator />
                    {visibleDashboardItems.map((item) => {
                      const IconComponent = item.icon
                      return (
                        <DropdownMenuItem key={item.id} asChild>
                          <Link
                            href={item.href}
                            className="flex items-center gap-2"
                            onClick={() => track(AnalyticsEvent.DashboardEntered, { source: 'org_menu' })}
                          >
                            <IconComponent size={16} weight="fill" />
                            <span>{t(item.labelKey)}</span>
                          </Link>
                        </DropdownMenuItem>
                      )
                    })}
                  </DropdownMenuContent>
                </DropdownMenu>
              </div>
            )}

            {session?.status === 'authenticated' && (
              <span aria-hidden className={`hidden lg:block w-px h-5 mx-1.5 bg-current opacity-15 ${colors.text}`} />
            )}
            <div className="hidden lg:flex">
              <HeaderProfileBox primaryColor={primaryColor} />
            </div>
            {/* Phone and tablet actions. Navigation lives in the bottom tab bar
                (MobileTabBar); the header keeps only what a native app puts
                top-right: the inbox when signed in, sign-in otherwise. */}
            <div className="flex lg:hidden items-center gap-1">
              {session?.status === 'authenticated' ? (
                <>
                  {!isDesktop && (
                    <NotificationBell
                      audience="personal"
                      withMessages
                      iconSize={24}
                      badgeClass="top-1 end-1"
                      className={`lh-press flex h-10 w-10 items-center justify-center rounded-full ${colors.iconBtn}`}
                    />
                  )}
                  <button
                    type="button"
                    onClick={() => window.dispatchEvent(new Event(OPEN_MOBILE_MORE_EVENT))}
                    className="lh-press flex h-10 w-10 items-center justify-center rounded-full"
                    aria-label={t('common.more')}
                  >
                    <UserAvatar border="border-2" rounded="rounded-full" width={32} />
                  </button>
                </>
              ) : session?.status === 'unauthenticated' ? (
                <Link
                  href={getUriWithOrg(orgslug, '/signup')}
                  className={`lh-press rounded-full px-4 py-2 text-sm font-semibold ${colors.signUpBtn}`}
                >
                  {t('auth.sign_up')}
                </Link>
              ) : null}
            </div>
          </div>
        </div>
      </nav>
      <MobileTabBar orgslug={orgslug} primaryColor={tabAccent} />

    </>
  )
}

const SttiHubLogo = ({ logoFilter }: { logoFilter: string }) => {
  return (
    <Image
      // A filter other than 'none' means the menu bar is dark.
      src={logoFilter === 'none' ? '/sttihub-wordmark.png' : '/sttihub-wordmark-light.png'}
      alt="STTI Hub logo"
      width={133}
      height={40}
      style={{ height: 'auto' }}
    />
  )
}
