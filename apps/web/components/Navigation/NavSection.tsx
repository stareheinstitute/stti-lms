'use client'
import React from 'react'
import { cn } from '@/lib/utils'

/** A group of rows. Collapsed, its title becomes a short divider. */
export default function NavSection({ label, collapsed, children, quiet = false }: {
  /** Left out for the first group, which needs no title. */
  label?: string
  collapsed: boolean
  children: React.ReactNode
  /** Secondary for now (still fully usable): dimmed until hovered or focused. */
  quiet?: boolean
}) {
  return (
    <div
      role="group"
      aria-label={label}
      data-quiet={quiet || undefined}
      // A group whose rows are all hidden for this role drops its title too.
      className={cn('flex flex-col gap-px [&:not(:has(a,button))]:hidden', quiet && 'opacity-60 transition-opacity hover:opacity-100 focus-within:opacity-100')}
    >
      {label && (collapsed ? (
        <div aria-hidden="true" className="mx-auto my-2 h-px w-6 bg-neutral-200" />
      ) : (
        <div aria-hidden="true" className="select-none truncate px-2.5 pb-1 pt-4 text-xs font-semibold uppercase tracking-wide text-neutral-500">
          {label}
        </div>
      ))}
      {children}
    </div>
  )
}
