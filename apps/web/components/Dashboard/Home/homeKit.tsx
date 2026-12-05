'use client'
import React from 'react'
import Link from 'next/link'
import { ArrowRight } from '@/lib/icons'

// Quiet "View all →" link for a card's header.
export function CardLink({ href, children }: { href: string; children: React.ReactNode }) {
  return (
    <Link
      href={href}
      className="inline-flex items-center gap-1 h-8 px-2.5 -me-2.5 rounded-lg text-xs font-semibold text-neutral-500 hover:text-neutral-900 hover:bg-neutral-100 transition-colors whitespace-nowrap focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-neutral-900/20"
    >
      {children}
      <ArrowRight size={12} className="rtl:rotate-180" />
    </Link>
  )
}

// Placeholder rows for list cards while they load.
export function ListSkeleton({ rows = 4 }: { rows?: number }) {
  return (
    <ul className="divide-y divide-neutral-100" aria-hidden>
      {Array.from({ length: rows }).map((_, i) => (
        <li key={i} className="flex items-center gap-3 px-5 py-3.5 animate-pulse">
          <div className="size-9 rounded-lg bg-neutral-100 shrink-0" />
          <div className="flex-1 min-w-0 space-y-2">
            <div className="h-3 w-3/5 rounded bg-neutral-100" />
            <div className="h-2.5 w-1/3 rounded bg-neutral-100" />
          </div>
        </li>
      ))}
    </ul>
  )
}
