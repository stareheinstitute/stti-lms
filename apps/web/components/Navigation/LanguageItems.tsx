'use client'
import React from 'react'
import { Check } from '@phosphor-icons/react'
import { useTranslation } from 'react-i18next'
import { changeLanguage } from '@/lib/i18n'
import { AVAILABLE_LANGUAGES } from '@/lib/languages'
import { DropdownMenuItem } from '@components/ui/dropdown-menu'

/** Every language as a menu item, the current one ticked. */
export default function LanguageItems() {
  const { t, i18n } = useTranslation()
  const current = i18n.language.split('-')[0]
  return (
    <>
      {AVAILABLE_LANGUAGES.map((language) => (
        <DropdownMenuItem
          key={language.code}
          onSelect={() => changeLanguage(language.code)}
          aria-current={current === language.code ? 'true' : undefined}
          className="justify-between"
        >
          <span className="flex flex-col">
            <span className="font-medium">{language.nativeName}</span>
            <span className="text-xs text-neutral-500">{t(language.translationKey)}</span>
          </span>
          {current === language.code && <Check size={16} weight="bold" className="text-[var(--stti-cobalt-ink)]" />}
        </DropdownMenuItem>
      ))}
    </>
  )
}
