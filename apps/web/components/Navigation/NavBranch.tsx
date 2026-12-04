'use client'
import React from 'react'
import Link from 'next/link'
import { CaretDown } from '@phosphor-icons/react'
import { useTranslation } from 'react-i18next'
import type { NavIcon } from '@/lib/navigation/dashboardNav'
import type { PlanLevel } from '@services/plans/plans'
import PlanBadge from '@components/Dashboard/Shared/PlanRestricted/PlanBadge'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@components/ui/dropdown-menu'
import { cn } from '@/lib/utils'
import { NAV_FOCUS_RING, NAV_IDLE, navRowClass } from './NavRow'

export interface BranchPage {
  id: string
  href: string
  label: string
  requiresPlan?: PlanLevel
  /** A quiet heading drawn above this entry, e.g. "Recent". */
  heading?: string
}

interface NavBranchProps {
  id: string
  href: string
  Icon: NavIcon
  label: string
  pages: BranchPage[]
  currentPage?: string
  current: boolean
  open: boolean
  onToggle: () => void
  collapsed: boolean
  tooltipSide: 'left' | 'right'
  plan: PlanLevel
}

/**
 * A destination with pages under it. In the sidebar the list opens in place:
 * the row goes to the destination, the arrow only shows or hides the list.
 * On the collapsed rail the icon opens the same list as a menu.
 */
export default function NavBranch(props: NavBranchProps) {
  return props.collapsed ? <RailBranch {...props} /> : <OpenBranch {...props} />
}

function PageLabel({ page, plan }: { page: BranchPage; plan: PlanLevel }) {
  return (
    <>
      <span className="min-w-0 truncate">{page.label}</span>
      {page.requiresPlan && <PlanBadge currentPlan={plan} requiredPlan={page.requiresPlan} />}
    </>
  )
}

function OpenBranch({ id, href, Icon, label, pages, currentPage, current, open, onToggle, plan }: NavBranchProps) {
  const { t } = useTranslation()
  const listId = `lh-nav-pages-${id}`
  // The highlight sits on the page you are on; the row takes it when the list is shut.
  const highlightRow = current && !open
  return (
    <div>
      <div className="flex items-center gap-0.5">
        <Link
          href={href}
          prefetch
          aria-current={highlightRow ? 'page' : undefined}
          className={cn(navRowClass(highlightRow), 'min-w-0 flex-1', current && open && 'text-neutral-900')}
        >
          <Icon size={18} weight={current ? 'fill' : 'regular'} className="shrink-0" />
          <span className="min-w-0 flex-1 truncate text-start">{label}</span>
        </Link>
        <button
          type="button"
          onClick={onToggle}
          aria-expanded={open}
          aria-controls={listId}
          aria-label={t('dashboard.nav.show_pages', { section: label })}
          className={cn('flex h-9 w-8 shrink-0 items-center justify-center rounded-lg transition-colors', NAV_IDLE, NAV_FOCUS_RING)}
        >
          <CaretDown size={12} weight="bold" aria-hidden className={cn('transition-transform', !open && '-rotate-90 rtl:rotate-90')} />
        </button>
      </div>
      <ul id={listId} hidden={!open} className="mt-px flex flex-col gap-px ps-7">
        {pages.map((page) => (
          <li key={page.id}>
            {page.heading && <div className="px-2.5 pb-0.5 pt-2 text-xs text-neutral-500">{page.heading}</div>}
            <Link
              href={page.href}
              aria-current={currentPage === page.id ? 'page' : undefined}
              className={cn(
                'flex h-8 items-center rounded-lg px-2.5 text-[13px] transition-colors',
                NAV_FOCUS_RING,
                currentPage === page.id ? 'lh-nav-current font-medium' : NAV_IDLE
              )}
            >
              <PageLabel page={page} plan={plan} />
            </Link>
          </li>
        ))}
      </ul>
    </div>
  )
}

function RailBranch({ Icon, label, pages, currentPage, current, tooltipSide, plan }: NavBranchProps) {
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <button type="button" aria-label={label} title={label} className={navRowClass(current, true)}>
          <Icon size={18} weight={current ? 'fill' : 'regular'} />
        </button>
      </DropdownMenuTrigger>
      <DropdownMenuContent side={tooltipSide} align="start" sideOffset={14} className="max-h-[70vh] w-60 overflow-y-auto" style={{ zIndex: 'var(--z-popover)' }}>
        <DropdownMenuLabel>{label}</DropdownMenuLabel>
        <DropdownMenuSeparator />
        {pages.map((page) => (
          <React.Fragment key={page.id}>
            {page.heading && <DropdownMenuLabel className="text-xs font-normal text-neutral-500">{page.heading}</DropdownMenuLabel>}
            <DropdownMenuItem asChild>
              <Link href={page.href} aria-current={currentPage === page.id ? 'page' : undefined} className={cn(currentPage === page.id && 'lh-nav-current')}>
                <PageLabel page={page} plan={plan} />
              </Link>
            </DropdownMenuItem>
          </React.Fragment>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
