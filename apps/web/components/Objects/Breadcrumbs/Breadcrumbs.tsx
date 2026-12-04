'use client'
import Link from 'next/link'
import React, { ReactNode } from 'react'
import { CaretLeft, CaretRight } from '@phosphor-icons/react'
import { useTranslation } from 'react-i18next'

export interface BreadcrumbItem {
  label: string
  href?: string
  icon?: ReactNode
}

interface BreadcrumbsProps {
  items: BreadcrumbItem[]
}

const LINK = 'rounded text-neutral-500 outline-none transition-colors hover:text-neutral-900 focus-visible:ring-2 focus-visible:ring-[var(--stti-cobalt-ink)]'

/**
 * Where you are, as a plain text trail. A single crumb would only repeat the
 * page title, so nothing is drawn. Phones show just the way back: the nearest
 * parent that has an address.
 */
export function Breadcrumbs({ items }: BreadcrumbsProps) {
  const { t } = useTranslation()
  if (items.length < 2) return null
  const parent = items.slice(0, -1).reverse().find((item) => item.href)

  return (
    <nav aria-label={t('dashboard.nav.breadcrumbs')} className="flex min-w-0 max-w-full items-center text-[13px] font-medium">
      {parent?.href && (
        <Link href={parent.href} data-back="" className={`${LINK} flex min-h-9 min-w-0 items-center gap-1 sm:hidden`}>
          <CaretLeft size={14} weight="bold" aria-hidden className="shrink-0 rtl:rotate-180" />
          <span className="sr-only">{t('common.back')}: </span>
          <span className="truncate">{parent.label}</span>
        </Link>
      )}
      <ol className={`min-w-0 max-w-full items-center gap-1.5 ${parent ? 'hidden sm:flex' : 'flex'}`}>
        {items.map((item, index) => {
          const isLast = index === items.length - 1
          const content = (
            <>
              {index === 0 && item.icon}
              <span className="truncate max-w-[150px] lg:max-w-[300px]">{item.label}</span>
            </>
          )
          return (
            <React.Fragment key={index}>
              {index > 0 && (
                <li aria-hidden className="shrink-0 text-neutral-400">
                  <CaretRight size={11} weight="bold" className="rtl:rotate-180" />
                </li>
              )}
              {/* The last crumb gives way first when the trail is too long. */}
              <li className={`flex items-center ${isLast ? 'min-w-0' : 'shrink-0'}`}>
                {item.href && !isLast ? (
                  <Link href={item.href} className={`${LINK} flex min-h-8 items-center gap-1.5`}>{content}</Link>
                ) : (
                  <span aria-current={isLast ? 'page' : undefined} className="flex min-h-8 min-w-0 items-center gap-1.5 text-neutral-900">{content}</span>
                )}
              </li>
            </React.Fragment>
          )
        })}
      </ol>
    </nav>
  )
}

export default Breadcrumbs
