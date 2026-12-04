'use client'
/**
 * What the account menu offers beyond the person's own pages: the mobile app
 * and, for staff, help. The menu closes when one is chosen, so the dialogs they
 * open are rendered beside the menu by `useAccountDialogs`, not inside it.
 */
import React, { useState } from 'react'
import dynamic from 'next/dynamic'
import { Book, ChatCircleDots, DeviceMobile, Globe, Question } from '@phosphor-icons/react'
import { useTranslation } from 'react-i18next'
import { DiscordIcon } from '@components/Objects/Icons/DiscordIcon'
import {
  DropdownMenuItem,
  DropdownMenuPortal,
  DropdownMenuSub,
  DropdownMenuSubContent,
  DropdownMenuSubTrigger,
} from '@components/ui/dropdown-menu'
import { HELP_LINKS } from '@/lib/navigation/helpLinks'

// Both open on demand, so they stay out of every page's first bundle.
const MobileAppDialog = dynamic(() => import('@components/Objects/Menus/MobileAppDialog'), { ssr: false })
const FeedbackModal = dynamic(() => import('@components/Objects/Modals/FeedbackModal').then((m) => m.FeedbackModal), { ssr: false })

const HELP_ICONS = { documentation: Book, website: Globe, discord: DiscordIcon }

export function useAccountDialogs(org: any, user: { username?: string; email?: string } | undefined) {
  // A dialog is mounted on first open and kept, so its close animation and any draft survive.
  const [mobile, setMobile] = useState<boolean | null>(null)
  const [feedback, setFeedback] = useState<boolean | null>(null)
  return {
    openMobileApp: () => setMobile(true),
    openFeedback: () => setFeedback(true),
    dialogs: (
      <>
        {mobile !== null && <MobileAppDialog org={org} orgslug={org?.slug} open={mobile} onOpenChange={setMobile} />}
        {feedback !== null && <FeedbackModal open={feedback} onOpenChange={setFeedback} theme="light" userName={user?.username} userEmail={user?.email} />}
      </>
    ),
  }
}

export function AccountMenuExtras({ showHelp, onMobileApp, onFeedback }: {
  showHelp: boolean
  onMobileApp: () => void
  onFeedback: () => void
}) {
  const { t } = useTranslation()
  return (
    <>
      <DropdownMenuItem onSelect={onMobileApp} className="flex items-center space-x-2">
        <DeviceMobile size={16} />
        <span>{t('mobile_app.title', 'Get the mobile app')}</span>
      </DropdownMenuItem>
      {showHelp && (
        <DropdownMenuSub>
          <DropdownMenuSubTrigger className="flex items-center gap-2 space-x-2">
            <Question size={14} />
            <span>{t('common.help')}</span>
          </DropdownMenuSubTrigger>
          <DropdownMenuPortal>
            <DropdownMenuSubContent>
              {HELP_LINKS.map((link) => {
                const Icon = HELP_ICONS[link.id]
                return (
                  <DropdownMenuItem key={link.id} asChild>
                    <a href={link.href} target="_blank" rel="noopener noreferrer" className="flex items-center gap-2">
                      <Icon size={16} />
                      <span>{t(link.labelKey)}</span>
                    </a>
                  </DropdownMenuItem>
                )
              })}
              <DropdownMenuItem onSelect={onFeedback} className="flex items-center gap-2">
                <ChatCircleDots size={16} />
                <span>{t('common.help_menu.report_feedback')}</span>
              </DropdownMenuItem>
            </DropdownMenuSubContent>
          </DropdownMenuPortal>
        </DropdownMenuSub>
      )}
    </>
  )
}
