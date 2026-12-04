'use client'
import React, { useState } from 'react'
import dynamic from 'next/dynamic'
import Link from 'next/link'
import {
  ArrowSquareOut,
  Book,
  ChatCircleDots,
  Gear,
  Globe,
  Moon,
  Question,
  ShoppingBag,
  SidebarSimple,
  SignOut,
  Sun,
} from '@phosphor-icons/react'
import { useTranslation } from 'react-i18next'
import { signOut } from '@components/Contexts/AuthContext'
import { useColorScheme } from '@components/Contexts/ColorSchemeContext'
import { DiscordIcon } from '@components/Objects/Icons/DiscordIcon'
import { FeedbackModal } from '@components/Objects/Modals/FeedbackModal'
import UserAvatar from '@components/Objects/UserAvatar'
import LanguageItems from '@components/Navigation/LanguageItems'
import { NAV_FOCUS_RING, NAV_IDLE, navRowClass } from '@components/Navigation/NavRow'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@components/ui/dropdown-menu'
import { Tooltip, TooltipContent, TooltipTrigger } from '@components/ui/tooltip'
import { getUriWithOrg } from '@services/config/config'
import { HELP_LINKS } from '@/lib/navigation/helpLinks'
import { getSttiHubVersion } from '@/lib/version'
import { cn } from '@/lib/utils'

const NotificationBell = dynamic(() => import('@components/Notifications/NotificationBell'), { ssr: false })

const HELP_ICONS = { documentation: Book, website: Globe, discord: DiscordIcon }
const MENU_LAYER = { zIndex: 'var(--z-popover)' }

type Side = 'left' | 'right'

interface SidebarFooterProps {
  orgSlug: string
  user: { username?: string; email?: string } | undefined
  collapsed: boolean
  tooltipSide: Side
  onExpand: () => void
}

/** Bottom of the sidebar: the way back to the site, then you, help and language. */
export default function SidebarFooter({ orgSlug, user, collapsed, tooltipSide, onExpand }: SidebarFooterProps) {
  const { t } = useTranslation()
  const iconButton = cn('flex h-9 shrink-0 items-center justify-center rounded-lg transition-colors', NAV_IDLE, NAV_FOCUS_RING, collapsed ? 'w-full' : 'w-9')
  const viewSite = (
    <Link href={getUriWithOrg(orgSlug, '/')} aria-label={t('dashboard.nav.view_site')} className={navRowClass(false, collapsed)}>
      <ArrowSquareOut size={18} className="shrink-0 rtl:-scale-x-100" />
      {!collapsed && <span className="truncate">{t('dashboard.nav.view_site')}</span>}
    </Link>
  )
  return (
    <div className="flex shrink-0 flex-col gap-1 border-t border-neutral-200 p-2">
      {collapsed ? (
        <>
          <RailTip label={t('dashboard.nav.view_site')} side={tooltipSide}>{viewSite}</RailTip>
          <RailTip label={t('dashboard.nav.expand_sidebar')} side={tooltipSide}>
            <button type="button" aria-label={t('dashboard.nav.expand_sidebar')} onClick={onExpand} className={iconButton}>
              <SidebarSimple size={18} data-dir-flip="" />
            </button>
          </RailTip>
        </>
      ) : (
        viewSite
      )}
      <div className={cn('flex items-center', collapsed ? 'flex-col-reverse gap-1' : 'gap-0.5')}>
        <div className={cn('min-w-0', collapsed ? 'w-full' : 'flex-1')}>
          <AccountMenu orgSlug={orgSlug} user={user} collapsed={collapsed} side={tooltipSide} />
        </div>
        {/* Collapsed rail: the needs-attention bell sits with the footer icons. */}
        {collapsed && (
          <NotificationBell audience="admin" side={tooltipSide} align="end" iconSize={18} iconWeight="regular" badgeRing="ring-white" badgeClass="-top-0.5 -end-0.5" escape="nav" tooltipSide={tooltipSide} className={iconButton} />
        )}
        <HelpMenu user={user} side={tooltipSide} triggerClass={iconButton} />
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <button type="button" aria-label={t('dashboard.nav.open_language_menu')} title={t('common.language')} className={iconButton}>
              <Globe size={18} />
            </button>
          </DropdownMenuTrigger>
          <DropdownMenuContent side={tooltipSide} align="end" sideOffset={14} className="max-h-96 w-60 overflow-y-auto" style={MENU_LAYER}>
            <LanguageItems />
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    </div>
  )
}

function RailTip({ label, side, children }: { label: string; side: Side; children: React.ReactElement }) {
  return (
    <Tooltip>
      <TooltipTrigger asChild>{children}</TooltipTrigger>
      <TooltipContent side={side} className="text-xs">{label}</TooltipContent>
    </Tooltip>
  )
}

function AccountMenu({ orgSlug, user, collapsed, side }: Pick<SidebarFooterProps, 'orgSlug' | 'user' | 'collapsed'> & { side: Side }) {
  const { t } = useTranslation()
  const { colorScheme, toggleColorScheme } = useColorScheme()
  const dark = colorScheme === 'dark'
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <button
          type="button"
          aria-label={t('dashboard.nav.open_account_menu')}
          className={cn('flex h-9 w-full items-center rounded-lg transition-colors', NAV_IDLE, NAV_FOCUS_RING, collapsed ? 'justify-center' : 'gap-2.5 px-1.5')}
        >
          <span className="shrink-0"><UserAvatar width={24} rounded="rounded-full" shadow="shadow-none" /></span>
          {!collapsed && <span className="min-w-0 flex-1 truncate text-start text-[13px] font-medium">{user?.username}</span>}
        </button>
      </DropdownMenuTrigger>
      <DropdownMenuContent side={side} align="end" sideOffset={14} className="w-60" style={MENU_LAYER}>
        <DropdownMenuLabel>
          <span className="block truncate">{user?.username}</span>
          <span className="block truncate text-xs font-normal text-neutral-500">{user?.email}</span>
        </DropdownMenuLabel>
        <DropdownMenuSeparator />
        <DropdownMenuItem asChild>
          <Link href="/account/general"><Gear size={16} /><span>{t('common.settings')}</span></Link>
        </DropdownMenuItem>
        <DropdownMenuItem asChild>
          <Link href={getUriWithOrg(orgSlug, '/account/purchases')}><ShoppingBag size={16} /><span>{t('account.purchases')}</span></Link>
        </DropdownMenuItem>
        <DropdownMenuItem onSelect={toggleColorScheme} data-testid="dash-theme-toggle">
          {dark ? <Sun size={16} /> : <Moon size={16} />}
          <span>{dark ? t('common.switch_to_light') : t('common.switch_to_dark')}</span>
        </DropdownMenuItem>
        <DropdownMenuSeparator />
        <DropdownMenuItem onSelect={() => signOut({ redirect: true, callbackUrl: getUriWithOrg(orgSlug, '/login') })} className="text-red-600">
          <SignOut size={16} data-dir-flip="" />
          <span>{t('user.sign_out')}</span>
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}

function HelpMenu({ user, side, triggerClass }: Pick<SidebarFooterProps, 'user'> & { side: Side; triggerClass: string }) {
  const { t } = useTranslation()
  const [feedbackOpen, setFeedbackOpen] = useState(false)
  const version = getSttiHubVersion()
  return (
    <>
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <button type="button" aria-label={t('dashboard.nav.open_help_menu')} title={t('common.help')} className={triggerClass}>
            <Question size={18} />
          </button>
        </DropdownMenuTrigger>
        <DropdownMenuContent side={side} align="end" sideOffset={14} className="w-60" style={MENU_LAYER}>
          <DropdownMenuLabel>{t('common.help')}</DropdownMenuLabel>
          <DropdownMenuSeparator />
          {HELP_LINKS.map((link) => {
            const Icon = HELP_ICONS[link.id]
            return (
              <DropdownMenuItem key={link.id} asChild>
                <a href={link.href} target="_blank" rel="noopener noreferrer"><Icon size={16} /><span>{t(link.labelKey)}</span></a>
              </DropdownMenuItem>
            )
          })}
          <DropdownMenuItem onSelect={() => setFeedbackOpen(true)}>
            <ChatCircleDots size={16} />
            <span>{t('common.help_menu.report_feedback')}</span>
          </DropdownMenuItem>
          <DropdownMenuSeparator />
          {/* Which STTI Hub this is. */}
          <DropdownMenuLabel className="text-xs font-normal tabular-nums text-neutral-500" title={version.buildFull ?? undefined}>
            STTI Hub {version.label}
          </DropdownMenuLabel>
        </DropdownMenuContent>
      </DropdownMenu>
      <FeedbackModal open={feedbackOpen} onOpenChange={setFeedbackOpen} theme="light" userName={user?.username} userEmail={user?.email} />
    </>
  )
}
