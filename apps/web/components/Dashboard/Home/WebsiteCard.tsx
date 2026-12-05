'use client'
/**
 * Dashboard home: the org's website in a small box: whether the home page is
 * live, the way into the builder and the public link. Reads only the small
 * site summary, never the page builder itself.
 */
import React, { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Check, Copy } from '@/lib/icons'
import { useOrg } from '@components/Contexts/OrgContext'
import { Panel, StatusDot, buttonClass } from '@/design'
import { getAbsoluteUriWithOrg } from '@services/config/config'
import { useHomeSite } from './homeData'
import { CardLink } from './homeKit'

export default function WebsiteCard() {
  const { t } = useTranslation()
  const org = useOrg() as any
  const { data: site } = useHomeSite()
  const home = site?.pages.find((p) => p.is_home)
  if (!org?.slug) return null
  const url = getAbsoluteUriWithOrg(org.slug, '/')

  return (
    <Panel as="section" className="px-5 pb-3 pt-4" data-testid="home-website-card">
      <div className="flex items-center justify-between gap-3">
        <h2 className="text-sm font-semibold text-neutral-900">{t('website.title')}</h2>
        <CardLink href="/dash/website">
          <span data-testid={home && !home.published ? 'home-design-homepage' : undefined}>
            {home && !home.published ? t('website.design_home') : t('website.home_card.open')}
          </span>
        </CardLink>
      </div>
      {home && (
        <p className="mt-1 flex items-center gap-1.5 text-xs text-neutral-600">
          <StatusDot status={home.published ? 'success' : 'warning'} />
          {home.published
            ? t('landingBuilder.card.live', { version: home.published_version })
            : t('dashboard.home.waiting.site_unpublished')}
        </p>
      )}
      <PublicLink url={url} />
    </Panel>
  )
}

function PublicLink({ url }: { url: string }) {
  const { t } = useTranslation()
  const [copied, setCopied] = useState(false)
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(url)
      setCopied(true)
      setTimeout(() => setCopied(false), 1800)
    } catch {
      /* clipboard blocked: the link can still be opened or selected */
    }
  }
  return (
    <div className="mt-1 flex items-center gap-1">
      <a href={url} target="_blank" rel="noreferrer" dir="ltr" className="min-w-0 flex-1 truncate text-start text-xs text-neutral-500 underline-offset-2 hover:text-neutral-900 hover:underline">
        {url.replace(/^https?:\/\//, '').replace(/\/$/, '')}
      </a>
      <button type="button" onClick={copy} className={buttonClass('ghost', 'icon')} aria-label={t(copied ? 'dashboard.home.waiting.link_copied' : 'dashboard.home.waiting.copy_link')} title={t(copied ? 'dashboard.home.waiting.link_copied' : 'dashboard.home.waiting.copy_link')}>
        {copied ? <Check size={14} /> : <Copy size={14} />}
      </button>
    </div>
  )
}
