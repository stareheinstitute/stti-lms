'use client'
/**
 * The building blocks of a phone "More" sheet: titled groups of large rows,
 * and the language picker every sheet ends with.
 */
import React, { useState } from 'react'
import Link from 'next/link'
import { CaretRight, Check, Globe } from '@phosphor-icons/react'
import { useTranslation } from 'react-i18next'
import { changeLanguage } from '@/lib/i18n'
import { AVAILABLE_LANGUAGES } from '@/lib/languages'
import type { NavIcon } from '@/lib/navigation/dashboardNav'
import { cn } from '@/lib/utils'

export function SheetGroup({ title, children }: { title?: string; children: React.ReactNode }) {
  return (
    <section className="space-y-1">
      {title && <h3 className="px-4 text-xs font-semibold uppercase tracking-wide text-neutral-500">{title}</h3>}
      <div className="mx-3 divide-y divide-neutral-200 overflow-hidden rounded-xl border border-neutral-200">{children}</div>
    </section>
  )
}

export function SheetRow({ href, external, onClick, Icon, label, trailing, tone = 'default', current }: {
  href?: string
  external?: boolean
  onClick?: () => void
  Icon: NavIcon
  label: string
  trailing?: React.ReactNode
  tone?: 'default' | 'danger'
  current?: boolean
}) {
  const danger = tone === 'danger'
  const body = (
    <>
      <Icon size={20} weight={current ? 'fill' : 'regular'} data-dir-flip={danger ? true : undefined} className={cn('shrink-0', !current && !danger && 'text-neutral-500')} />
      <span className="flex-1 truncate text-[15px] font-medium">{label}</span>
      {trailing ?? (href && <CaretRight size={14} weight="bold" aria-hidden className="shrink-0 text-neutral-400 rtl:rotate-180" />)}
    </>
  )
  const className = cn(
    'lh-press flex min-h-12 w-full items-center gap-3 px-3 text-start',
    current ? 'lh-nav-current' : danger ? 'text-red-600 active:bg-neutral-100' : 'text-neutral-900 active:bg-neutral-100'
  )
  if (href && external) {
    return <a href={href} target="_blank" rel="noopener noreferrer" className={className}>{body}</a>
  }
  if (href) {
    return <Link href={href} onClick={onClick} aria-current={current ? 'page' : undefined} className={className}>{body}</Link>
  }
  return <button type="button" onClick={onClick} className={className}>{body}</button>
}

/** A "Language" row that opens into the list of languages. */
export function LanguageRows() {
  const { t, i18n } = useTranslation()
  const [open, setOpen] = useState(false)
  const current = i18n.language.split('-')[0]
  return (
    <>
      <SheetRow
        Icon={Globe}
        label={t('common.language')}
        onClick={() => setOpen((value) => !value)}
        trailing={<span className="text-sm font-medium uppercase text-neutral-500">{current}</span>}
      />
      {open &&
        AVAILABLE_LANGUAGES.map((language) => (
          <button
            key={language.code}
            type="button"
            onClick={() => { changeLanguage(language.code); setOpen(false) }}
            aria-current={current === language.code ? 'true' : undefined}
            className="flex min-h-11 w-full items-center justify-between pe-4 ps-11 text-start text-[15px] text-neutral-700 active:bg-neutral-100"
          >
            <span>{language.nativeName}</span>
            {current === language.code && <Check size={16} weight="bold" className="text-[var(--stti-cobalt-ink)]" />}
          </button>
        ))}
    </>
  )
}
