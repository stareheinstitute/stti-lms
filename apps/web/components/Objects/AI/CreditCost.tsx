'use client'
// One way to show AI credits everywhere: the same icon and wording before a
// request ("About 12 credits") and after it ("Used 7 credits"), plus the
// out-of-credits notice. Numbers come from the API (prices
// table, X-AI-Credits-Used, stream `credits`); this file never invents them.
import React from 'react'
import { useTranslation } from 'react-i18next'
import { Lightning } from '@/lib/icons'

type Tone = 'light' | 'dark'

/** The credits icon. Use this, not another glyph, wherever credits appear. */
export function CreditsIcon({ size = 12, tone = 'light', className = '' }: { size?: number; tone?: Tone; className?: string }) {
  return (
    <Lightning
      size={size}
      weight="fill"
      aria-hidden="true"
      className={`flex-none ${tone === 'dark' ? 'text-violet-300/80' : 'text-violet-500'} ${className}`}
    />
  )
}

export function CreditCost({
  credits,
  kind = 'estimate',
  tone = 'light',
  className = '',
  total = false,
}: {
  credits: number | null | undefined
  kind?: 'estimate' | 'used'
  tone?: Tone
  className?: string
  /** A bulk action's total ("About 24 credits in total"). */
  total?: boolean
}) {
  const { t } = useTranslation()
  if (credits == null || credits < 0) return null
  if (kind === 'estimate' && credits === 0) return null
  const label =
    kind === 'used'
      ? t('ai_credits.used', { count: credits, defaultValue: credits === 1 ? 'Used {{count}} credit' : 'Used {{count}} credits' })
      : total
        ? t('ai_credits.estimate_total', { count: credits, defaultValue: credits === 1 ? 'About {{count}} credit in total' : 'About {{count}} credits in total' })
        : t('ai_credits.estimate', { count: credits, defaultValue: credits === 1 ? 'About {{count}} credit' : 'About {{count}} credits' })
  return (
    <span
      data-testid={`credit-cost-${kind}`}
      className={`inline-flex items-center gap-1 text-[12px] tabular-nums ${tone === 'dark' ? 'text-white/45' : 'text-neutral-500'} ${className}`}
    >
      <CreditsIcon size={11} tone={tone} />
      {label}
    </span>
  )
}

/** "Out of credits": what happened. */
export function OutOfCreditsNotice({ tone = 'light', className = '' }: { tone?: Tone; className?: string }) {
  const { t } = useTranslation()
  const dark = tone === 'dark'
  return (
    <div
      role="alert"
      data-testid="out-of-credits"
      className={`flex items-start gap-2.5 rounded-xl px-3.5 py-3 text-[13px] ${
        dark ? 'bg-rose-500/[0.08] ring-1 ring-inset ring-rose-300/20 text-rose-100/90' : 'bg-rose-50 ring-1 ring-inset ring-rose-200 text-rose-800'
      } ${className}`}
    >
      <CreditsIcon size={14} tone={tone} className="mt-0.5" />
      <div className="min-w-0 flex-1">
        <p className="font-semibold">{t('ai_credits.out.title', { defaultValue: 'Your organization is out of AI credits' })}</p>
        <p className={dark ? 'text-rose-100/70' : 'text-rose-700/90'}>
          {t('ai_credits.out.body', { defaultValue: 'AI features are paused until you add credits or move to a plan with more.' })}
        </p>
      </div>
    </div>
  )
}
