'use client'
import React, { useState } from 'react'
import {
  ArrowSquareOut,
  Bell,
  Book,
  ChatCircleDots,
  Gear,
  Globe,
  MagnifyingGlass,
  Moon,
  SignOut,
  Sun,
} from '@phosphor-icons/react'
import { useTranslation } from 'react-i18next'
import { signOut } from '@components/Contexts/AuthContext'
import { useColorScheme } from '@components/Contexts/ColorSchemeContext'
import { useCommandPalette } from '@components/Dashboard/CommandPalette/CommandPaletteContext'
import { DiscordIcon } from '@components/Objects/Icons/DiscordIcon'
import { FeedbackModal } from '@components/Objects/Modals/FeedbackModal'
import UserAvatar from '@components/Objects/UserAvatar'
import BrandTile from '@components/Navigation/BrandTile'
import CreateMenu from '@components/Navigation/CreateMenu'
import { LanguageRows, SheetGroup, SheetRow } from '@components/Navigation/MenuSheet'
import type { useDashboardViewer } from '@components/Navigation/useDashboardViewer'
import { Dialog, DialogContent, DialogTitle } from '@components/ui/dialog'
import { getUriWithOrg } from '@services/config/config'
import type { NavSection } from '@/lib/navigation/dashboardNav'
import { HELP_LINKS } from '@/lib/navigation/helpLinks'

const HELP_ICONS = { documentation: Book, website: Globe, discord: DiscordIcon }

interface DashMoreSheetProps {
  open: boolean
  onClose: () => void
  org: any
  user: { username?: string; email?: string } | undefined
  /** The destinations that did not fit in the tab bar, still grouped. */
  sections: NavSection[]
  currentId: string | undefined
  unread: number
  viewer: ReturnType<typeof useDashboardViewer>
}

/** Everything the phone tab bar has no room for. */
export default function DashMoreSheet({ open, onClose, org, user, sections, currentId, unread, viewer }: DashMoreSheetProps) {
  const { t } = useTranslation()
  const { colorScheme, toggleColorScheme } = useColorScheme()
  const { toggle: openSearch } = useCommandPalette()
  const [feedbackOpen, setFeedbackOpen] = useState(false)
  const dark = colorScheme === 'dark'
  return (
    <>
      <Dialog open={open} onOpenChange={(next) => { if (!next) onClose() }}>
        <DialogContent className="flex max-h-[85dvh] flex-col bg-white p-0 [&>button:last-child]:hidden">
          <DialogTitle className="sr-only">{t('common.more')}</DialogTitle>
          <div className="flex-1 space-y-4 overflow-y-auto overscroll-contain pb-4 pt-7">
            <div className="flex items-center gap-3 px-4">
              <BrandTile org={org} className="h-10 w-10" />
              <p className="min-w-0 flex-1 truncate text-base font-semibold text-neutral-900">{org?.name}</p>
            </div>
            <div className="px-3">
              <CreateMenu canCreateCourse={viewer.canCreateCourse} canSeeUsers={viewer.canSeeUsers} />
            </div>
            <SheetGroup>
              <SheetRow Icon={MagnifyingGlass} label={t('common.search')} onClick={() => { onClose(); openSearch() }} />
            </SheetGroup>
            {sections.map((section) => (
              <SheetGroup key={section.id} title={section.labelKey ? t(section.labelKey) : undefined}>
                {section.items.map((item) => (
                  <SheetRow key={item.id} href={item.href} Icon={item.Icon} label={t(item.labelKey, { defaultValue: item.fallback })} current={item.id === currentId} onClick={onClose} />
                ))}
              </SheetGroup>
            ))}
            <div className="mx-4 flex items-center gap-3">
              <UserAvatar width={40} rounded="rounded-full" shadow="shadow-none" />
              <div className="min-w-0 flex-1">
                <p className="truncate text-[15px] font-semibold leading-tight text-neutral-900">{user?.username}</p>
                <p className="truncate text-xs text-neutral-500">{user?.email}</p>
              </div>
            </div>
            <SheetGroup>
              <SheetRow
                href="/dash/notifications"
                Icon={Bell}
                label={t('notifications.admin_title')}
                onClick={onClose}
                trailing={unread > 0 ? (
                  <span className="h-5 min-w-5 rounded-full bg-red-600 px-1.5 text-center text-[11px] font-bold leading-5 tabular-nums text-[#ffffff]">{unread > 99 ? '99+' : unread}</span>
                ) : undefined}
              />
              <SheetRow href="/account/general" Icon={Gear} label={t('common.settings')} onClick={onClose} />
              <SheetRow href={getUriWithOrg(org.slug, '/')} Icon={ArrowSquareOut} label={t('dashboard.nav.view_site')} onClick={onClose} />
            </SheetGroup>
            <SheetGroup>
              <SheetRow Icon={dark ? Sun : Moon} label={dark ? t('common.switch_to_light') : t('common.switch_to_dark')} onClick={toggleColorScheme} />
              <LanguageRows />
              {HELP_LINKS.map((link) => (
                <SheetRow key={link.id} href={link.href} external Icon={HELP_ICONS[link.id]} label={t(link.labelKey)} />
              ))}
              <SheetRow Icon={ChatCircleDots} label={t('common.help_menu.report_feedback')} onClick={() => { onClose(); setFeedbackOpen(true) }} />
              <SheetRow Icon={SignOut} tone="danger" label={t('user.sign_out')} onClick={() => signOut({ redirect: true, callbackUrl: getUriWithOrg(org.slug, '/login') })} />
            </SheetGroup>
          </div>
        </DialogContent>
      </Dialog>
      <FeedbackModal open={feedbackOpen} onOpenChange={setFeedbackOpen} theme="light" userName={user?.username} userEmail={user?.email} />
    </>
  )
}
