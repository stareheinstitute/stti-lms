'use client'
// Footer lines for the sign-in and account screens.
//
// AuthFooter:      links to the Terms of Service and Privacy Policy under the auth
//                  forms, shown only when a platform URL is configured so nobody
//                  is asked to agree to pages that do not exist.
// CopyrightFooter: the product name for app surfaces (/home, onboarding).
//
// Both carry the credits link. It must stay: that page credits the upstream
// authors and tells users how to get the source code (AGPL-3.0).
import React from 'react'
import { useTranslation } from 'react-i18next'
import { getPlatformUrl } from '@services/config/config'

function CreditsLink({ className }: { className: string }) {
  const { t } = useTranslation()
  return (
    <a href="/credits.html" className={`underline underline-offset-2 ${className}`}>
      {t('common.credits', { defaultValue: 'Credits' })}
    </a>
  )
}

export function AuthFooter({ className = '' }: { className?: string }) {
  const { t } = useTranslation()
  const termsUrl = getPlatformUrl('/terms')
  const privacyUrl = getPlatformUrl('/privacy')
  const link = 'underline underline-offset-2 text-black/55 hover:text-black/75'
  return (
    <div className={`pb-6 pt-4 text-center px-4 sm:px-8 text-xs text-black/35 ${className}`}>
      {termsUrl && privacyUrl && (
        <p className="mb-1">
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
      )}
      <CreditsLink className="text-black/55 hover:text-black/75" />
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
  const link = tone === 'dark' ? 'text-white/60 hover:text-white/80' : 'text-black/55 hover:text-black/75'
  return (
    <footer className={`w-full py-6 px-6 text-center text-xs ${base} ${className}`}>
      {t('common.copyright', { defaultValue: 'STTI Hub', year })} {year}
      {' · '}
      <CreditsLink className={link} />
    </footer>
  )
}
