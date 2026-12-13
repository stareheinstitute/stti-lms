'use client'
import React from 'react'
import { useQuery } from '@tanstack/react-query'
import { useSearchParams } from 'next/navigation'
import { useTranslation } from 'react-i18next'
import { BTN_PRIMARY_SM, BTN_SECONDARY_SM, Chip, SectionCard } from '@components/Dashboard/Shared/DashKit/DashKit'
import { googleConnectUrl, googleDisconnect, googleStatus } from '@services/classes/sessions'
import { useClassApi } from './useClassApi'

/** Administrators connect the institute's Google account here so staff can create Meet links. */
export default function MeetingServices({ orgId }: { orgId: number }) {
  const { t } = useTranslation()
  const { token, busy, change, ready } = useClassApi()
  const justConnected = useSearchParams()?.get('google') === 'connected'
  const { data } = useQuery({
    queryKey: ['classes-area', 'google-status', orgId],
    queryFn: () => googleStatus(orgId, token),
    enabled: ready,
  })

  const connect = async () => {
    const found = await change(() => googleConnectUrl(orgId, token))
    if (found) window.location.assign(found.url)
  }

  return (
    <SectionCard title={t('classes_area.meeting_services.title')} description={t('classes_area.meeting_services.hint')}>
      <div className="flex flex-wrap items-center gap-3 text-sm">
        <span className="font-semibold text-neutral-900">Google Meet</span>
        {data?.connected ? (
          <>
            <Chip tone="emerald">{t('classes_area.meeting_services.connected')}</Chip>
            {data.account_email && <span className="text-neutral-500">{data.account_email}</span>}
            <button type="button" disabled={busy} onClick={() => change(() => googleDisconnect(orgId, token))} className={BTN_SECONDARY_SM}>
              {t('classes_area.meeting_services.disconnect')}
            </button>
          </>
        ) : data && !data.configured ? (
          <Chip tone="amber">{t('classes_area.meeting_services.not_configured')}</Chip>
        ) : (
          <button type="button" disabled={busy || !data} onClick={connect} className={BTN_PRIMARY_SM}>
            {t('classes_area.meeting_services.connect')}
          </button>
        )}
        {justConnected && !data?.connected && <span className="text-neutral-500">{t('classes_area.meeting_services.refreshing')}</span>}
      </div>
    </SectionCard>
  )
}
