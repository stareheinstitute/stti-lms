'use client'
import React from 'react'
import Link from 'next/link'
import type { NavIcon } from '@/lib/navigation/dashboardNav'
import { Tooltip, TooltipContent, TooltipTrigger } from '@components/ui/tooltip'
import { cn } from '@/lib/utils'

export const NAV_FOCUS_RING = 'outline-none focus-visible:ring-2 focus-visible:ring-[var(--stti-cobalt-ink)]'
export const NAV_IDLE = 'text-neutral-600 hover:bg-neutral-100 hover:text-neutral-900'

/** The shared shape of a menu row: 36px high, 14px label, marked when current. */
export function navRowClass(current: boolean, collapsed = false) {
  return cn(
    'flex h-9 w-full items-center rounded-lg text-sm font-medium transition-colors',
    NAV_FOCUS_RING,
    current ? 'lh-nav-current' : NAV_IDLE,
    collapsed ? 'justify-center' : 'gap-2.5 px-2.5'
  )
}

/** One destination in the sidebar. On the collapsed rail a tooltip names it. */
export default function NavRow({ href, Icon, label, collapsed, current, tooltipSide, onClick }: {
  href: string
  Icon: NavIcon
  label: string
  collapsed: boolean
  current: boolean
  tooltipSide: 'left' | 'right'
  onClick?: () => void
}) {
  const link = (
    // Full prefetch: dashboard pages are dynamic, so the default would only
    // fetch the route shell and the click would still wait on the server.
    <Link
      href={href}
      prefetch
      aria-label={label}
      aria-current={current ? 'page' : undefined}
      onClick={onClick}
      className={navRowClass(current, collapsed)}
    >
      <Icon size={18} weight={current ? 'fill' : 'regular'} className="shrink-0" />
      {!collapsed && <span className="min-w-0 flex-1 truncate text-start">{label}</span>}
    </Link>
  )
  if (!collapsed) return link
  return (
    <Tooltip>
      <TooltipTrigger asChild>{link}</TooltipTrigger>
      <TooltipContent side={tooltipSide} className="text-xs">{label}</TooltipContent>
    </Tooltip>
  )
}
