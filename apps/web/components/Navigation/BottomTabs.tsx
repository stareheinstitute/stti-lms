'use client'
import React from 'react'
import Link, { type LinkProps } from 'next/link'
import type { NavIcon } from '@/lib/navigation/dashboardNav'
import { cn } from '@/lib/utils'

export interface BottomTab {
  key: string
  label: string
  Icon: NavIcon
  active: boolean
  /** A tab is a link or, without an address, a button. */
  href?: string
  onClick?: () => void
  prefetch?: LinkProps['prefetch']
  /** Red dot: something here needs attention. */
  dot?: boolean
}

interface BottomTabsProps extends Omit<React.HTMLAttributes<HTMLElement>, 'color'> {
  tabs: BottomTab[]
  /** Color of the current tab; the institute's cobalt unless the organization sets one. */
  accent?: string
}

/** The phone and tablet tab bar, shared by the learner site and the dashboard. */
export default function BottomTabs({ tabs, accent, className, ...nav }: BottomTabsProps) {
  return (
    <nav
      {...nav}
      className={cn('lh-bottom-bleed fixed inset-x-0 bottom-0 border-t border-neutral-200 bg-white', className)}
      style={{ zIndex: 'var(--z-nav)', paddingBottom: 'var(--lh-safe-bottom)' }}
    >
      <ul className="mx-auto flex max-w-xl items-stretch justify-around" style={{ height: 'var(--lh-tabbar-h)' }}>
        {tabs.map(({ key, label, Icon, active, href, onClick, prefetch, dot }) => {
          const inner = (
            <span className="relative flex h-full w-full flex-col items-center justify-center gap-[3px]">
              <Icon size={24} weight={active ? 'fill' : 'regular'} />
              <span className={cn('max-w-[72px] truncate text-[11px] leading-none', active ? 'font-semibold' : 'font-medium')}>{label}</span>
              {dot && <span aria-hidden className="absolute start-1/2 top-2 ms-2 size-2 rounded-full bg-red-500 ring-2 ring-white" />}
            </span>
          )
          const shared = {
            className: cn('lh-press flex min-w-0 flex-1 select-none outline-none focus-visible:bg-neutral-100', !active && 'text-neutral-500'),
            style: active ? { color: accent || 'var(--stti-cobalt-ink)' } : undefined,
          }
          return (
            <li key={key} className="flex min-w-0 flex-1">
              {href ? (
                <Link {...shared} href={href} prefetch={prefetch} aria-current={active ? 'page' : undefined}>{inner}</Link>
              ) : (
                <button {...shared} type="button" onClick={onClick} aria-label={label}>{inner}</button>
              )}
            </li>
          )
        })}
      </ul>
    </nav>
  )
}
