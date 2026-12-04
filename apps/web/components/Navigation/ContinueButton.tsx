'use client'
import React from 'react'
import Link from 'next/link'
import { Play } from '@phosphor-icons/react'
import { useTranslation } from 'react-i18next'
import { cn } from '@/lib/utils'
import { useContinueTarget } from './useContinueTarget'

/** One click back into the lesson you were on. Not drawn when nothing is in progress. */
export default function ContinueButton({ orgslug, className }: { orgslug: string; className?: string }) {
  const { t } = useTranslation()
  const target = useContinueTarget(orgslug)
  if (!target) return null
  return (
    <Link
      href={target.href}
      title={target.courseName}
      aria-label={`${t('common.continue')}: ${target.courseName}`}
      className={cn(
        'flex h-9 shrink-0 items-center gap-1.5 rounded-lg bg-[var(--stti-cobalt)] px-3 text-sm font-semibold text-[#ffffff] outline-none transition-colors hover:bg-[var(--stti-cobalt-hover)] focus-visible:ring-2 focus-visible:ring-[var(--stti-cobalt-ink)] focus-visible:ring-offset-2',
        className
      )}
    >
      <Play size={14} weight="fill" aria-hidden className="rtl:-scale-x-100" />
      {t('common.continue')}
    </Link>
  )
}
