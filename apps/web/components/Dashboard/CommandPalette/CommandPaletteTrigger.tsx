'use client'
import React from 'react'
import { MagnifyingGlass } from '@phosphor-icons/react'
import { useTranslation } from 'react-i18next'
import { useCommandPalette } from './CommandPaletteContext'
import { useIsMac } from '@/hooks/useIsMac'

interface Props {
  isCollapsed?: boolean
}

export default function CommandPaletteTrigger({ isCollapsed = false }: Props) {
  const { t } = useTranslation()
  const { setOpen } = useCommandPalette()
  const isMac = useIsMac()

  if (isCollapsed) {
    return (
      <button
        type="button"
        onClick={() => setOpen(true)}
        aria-label={t('dashboard.search.trigger')}
        className="flex h-9 w-full items-center justify-center rounded-lg text-neutral-600 transition-colors hover:bg-neutral-100 hover:text-neutral-900"
      >
        <MagnifyingGlass size={18} />
      </button>
    )
  }

  return (
    <button
      type="button"
      onClick={() => setOpen(true)}
      aria-label={t('dashboard.search.trigger')}
      className="group flex h-9 w-full items-center gap-2 rounded-lg border border-neutral-200 bg-neutral-50 px-2.5 text-start transition-colors hover:bg-neutral-100"
    >
      <MagnifyingGlass size={14} className="shrink-0 text-neutral-500" />
      <span className="flex-1 text-[13px] text-neutral-500 group-hover:text-neutral-700">
        {t('dashboard.search.trigger')}
      </span>
      <kbd className="hidden sm:inline-flex shrink-0 h-[18px] items-center rounded border border-neutral-200 bg-white px-1.5 font-sans text-[10.5px] font-medium leading-none tracking-wide text-neutral-500">
        {isMac ? '⌘K' : 'Ctrl K'}
      </kbd>
    </button>
  )
}
