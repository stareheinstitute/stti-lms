'use client'
import React from 'react'
import { useTranslation } from 'react-i18next'

/** The id the shell gives its page content. */
export const MAIN_CONTENT_ID = 'lh-main'

/** First keyboard stop on a page: jumps past the menus to the content. Invisible until focused. */
export default function SkipLink() {
  const { t } = useTranslation()
  return (
    <a
      href={`#${MAIN_CONTENT_ID}`}
      className="sr-only focus:not-sr-only focus:fixed focus:start-3 focus:top-3 focus:z-[var(--z-critical)] focus:rounded-lg focus:bg-[var(--stti-cobalt)] focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-[#ffffff]"
    >
      {t('dashboard.nav.skip_to_content')}
    </a>
  )
}
