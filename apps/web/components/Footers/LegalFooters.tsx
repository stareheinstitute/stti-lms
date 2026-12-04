'use client'
import React from 'react'
import { useTranslation } from 'react-i18next'
import { getPlatformUrl } from '@services/config/config'

export function AuthFooter({ className = '' }: { className?: string }) {
  const { t } = useTranslation()
  const termsUrl = getPlatformUrl('/terms')
  const privacyUrl = getPlatformUrl('/privacy')
  if (!termsUrl || !privacyUrl) return null
  const link = 'underline underline-offset-2 text-black/55 hover:text-black/75'
  return (
    <div className={`pb-6 pt-4 text-center px-4 sm:px-8 text-xs text-black/35 ${className}`}>
      <p>
        {t('auth.terms_text', { defaultValue: "By continuing, you agree to STTI Hub's" })}{' '}
        <a href={termsUrl} target="_blank" rel="noopener noreferrer" className={link}>
          {t('auth.terms_of_service', { defaultValue: 'Terms of Service' })}
        </a>{' '}
        {t('auth.and', { defaultValue: 'and' })}{' '}
        <a href={privacyUrl} target="_blank" rel="noopener noreferrer" className={link}>
          {t('auth.privacy_policy', { defaultValue: 'Privacy Policy' })}
        </a>
        .
      </p>
    </div>
  )
}

export function CopyrightFooter({
  year,
  className = '',
  tone = 'light',
}: {
  year: number
  className?: string
  // `light` → dark text on light bg; `dark` → light text on dark bg.
  tone?: 'light' | 'dark'
}) {
  const { t } = useTranslation()
  const base = tone === 'dark' ? 'text-white/40' : 'text-black/35'
  return (
    <footer className={`w-full py-6 px-6 text-center text-xs ${base} ${className}`}>
      {t('common.copyright', { defaultValue: 'STTI Hub', year })} {year}
    </footer>
  )
}
