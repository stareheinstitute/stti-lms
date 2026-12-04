'use client'
import React, { useLayoutEffect, useRef, useState } from 'react'
import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { CaretDown } from '@phosphor-icons/react'
import { useTranslation } from 'react-i18next'
import { ShortcutHint } from '@components/Objects/Shortcuts/ShortcutHint'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@components/ui/dropdown-menu'
import { isClientRenderedLearnerRoute } from '@/lib/query/learnerQueries'
import { fitLinks } from '@/lib/navigation/fitLinks'
import { isCurrentLearnerPage, pagePath } from '@/lib/navigation/learnerPath'
import { cn } from '@/lib/utils'
import type { OrgMenuItem } from './OrgMenuLinks'

const GAP = 4
const LINK = 'flex h-9 items-center gap-1 whitespace-nowrap rounded-lg px-3 text-sm font-semibold outline-none transition-colors focus-visible:ring-2 focus-visible:ring-current'

/** Which of the links fit the row; re-measured whenever the row or a label changes width. */
function useVisibleCount(count: number) {
  const rowRef = useRef<HTMLDivElement>(null)
  const rulerRef = useRef<HTMLDivElement>(null)
  const [visible, setVisible] = useState(count)
  useLayoutEffect(() => {
    const row = rowRef.current
    const ruler = rulerRef.current
    if (!row || !ruler) return
    const measure = () => {
      const widths = Array.from(ruler.children, (child) => (child as HTMLElement).offsetWidth)
      const more = widths.pop() ?? 0
      setVisible(fitLinks(widths, row.clientWidth, GAP, more))
    }
    measure()
    const observer = new ResizeObserver(measure)
    observer.observe(row)
    observer.observe(ruler)
    return () => observer.disconnect()
  }, [count])
  return { rowRef, rulerRef, visible }
}

/**
 * The header's text links. Every link keeps its label; the ones that do not
 * fit move into "More" instead of turning into bare icons.
 */
export default function HeaderLinks({ items, textClass, onColor }: {
  items: OrgMenuItem[]
  /** Link color for the header's background. */
  textClass: string
  /** The header has its own background color, so the current link is tinted from the text. */
  onColor: boolean
}) {
  const { t } = useTranslation()
  const path = pagePath(usePathname() || '/')
  const { rowRef, rulerRef, visible } = useVisibleCount(items.length)
  const isCurrent = (item: OrgMenuItem) => !item.external && isCurrentLearnerPage(path, item.href)
  const overflow = items.slice(visible)
  const linkClass = (current: boolean) =>
    cn(LINK, current && !onColor ? 'lh-nav-current' : cn(textClass, current ? 'bg-current/15' : 'hover:bg-current/10'))

  return (
    <div ref={rowRef} className="relative min-w-0 flex-1">
      {/* Off-screen copy of every label, measured to decide what fits. */}
      <div ref={rulerRef} aria-hidden className="pointer-events-none invisible absolute start-0 top-0 flex h-0 overflow-hidden">
        {items.map((item) => <span key={item.key} className={LINK}>{item.label}</span>)}
        <span className={LINK}>{t('common.more')}<CaretDown size={12} /></span>
      </div>
      <ul className="flex items-center overflow-hidden p-0.5" style={{ gap: GAP }}>
        {items.slice(0, visible).map((item) => (
          <li key={item.key} className="shrink-0">
            <HeaderLink item={item} current={isCurrent(item)} className={linkClass(isCurrent(item))} />
          </li>
        ))}
        {overflow.length > 0 && (
          <li className="shrink-0">
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <button type="button" className={linkClass(overflow.some(isCurrent))}>
                  {t('common.more')}
                  <CaretDown size={12} weight="bold" aria-hidden />
                </button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="start" className="w-56">
                {overflow.map((item) => (
                  <DropdownMenuItem key={item.key} asChild>
                    <HeaderLink item={item} current={isCurrent(item)} className={cn(isCurrent(item) && 'lh-nav-current')} plain />
                  </DropdownMenuItem>
                ))}
              </DropdownMenuContent>
            </DropdownMenu>
          </li>
        )}
      </ul>
    </div>
  )
}

type HeaderLinkProps = React.AnchorHTMLAttributes<HTMLAnchorElement> & {
  item: OrgMenuItem
  current: boolean
  /** Inside a menu, where a hover hint would get in the way. */
  plain?: boolean
}

const HeaderLink = React.forwardRef<HTMLAnchorElement, HeaderLinkProps>(function HeaderLink({ item, current, plain, ...rest }, ref) {
  const { t } = useTranslation()
  if (item.external) {
    return <a {...rest} ref={ref} href={item.href} target="_blank" rel="noopener noreferrer">{item.label}</a>
  }
  // Pages whose body loads its own data are prefetched in full, so the click
  // needs no server round trip; the rest keep the default.
  const link = (
    <Link {...rest} ref={ref} href={item.href} aria-current={current ? 'page' : undefined} prefetch={isClientRenderedLearnerRoute(item.href) ? true : undefined}>
      {item.label}
    </Link>
  )
  if (plain || !item.shortcut) return link
  return <ShortcutHint label={t('shortcuts.go_to', { page: item.label })} keys={item.shortcut}>{link}</ShortcutHint>
})
