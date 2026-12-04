'use client'
import React from 'react'
import Link from 'next/link'
import { Plus } from '@phosphor-icons/react'
import { useTranslation } from 'react-i18next'
import { createActions, type CreateRights } from '@/lib/navigation/dashboardNav'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@components/ui/dropdown-menu'
import { cn } from '@/lib/utils'
import { NAV_FOCUS_RING } from './NavRow'

/** The dashboard's one "make something new" button. Nothing to offer, nothing drawn. */
export default function CreateMenu({ collapsed = false, side = 'bottom', ...rights }: CreateRights & {
  collapsed?: boolean
  side?: 'bottom' | 'left' | 'right'
}) {
  const { t } = useTranslation()
  const actions = createActions(rights)
  if (actions.length === 0) return null
  const label = t('dashboard.nav.create')
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <button
          type="button"
          aria-label={label}
          className={cn(
            'flex h-9 w-full items-center justify-center gap-2 rounded-lg bg-[var(--stti-cobalt)] text-sm font-semibold text-[#ffffff] transition-colors hover:bg-[var(--stti-cobalt-hover)]',
            NAV_FOCUS_RING,
            'focus-visible:ring-offset-2'
          )}
        >
          <Plus size={16} weight="bold" aria-hidden />
          {!collapsed && <span>{label}</span>}
        </button>
      </DropdownMenuTrigger>
      <DropdownMenuContent side={side} align="start" className="w-56" style={{ zIndex: 'var(--z-popover)' }}>
        {actions.map(({ id, href, labelKey, Icon }) => (
          <DropdownMenuItem key={id} asChild>
            <Link href={href}>
              <Icon size={16} />
              <span>{t(labelKey)}</span>
            </Link>
          </DropdownMenuItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
