'use client'
import React, { use } from 'react'
import Link from 'next/link'
import { useTranslation } from 'react-i18next'
import { useClassApi } from '@components/Dashboard/Classes/useClassApi'
import TicketThread from '@components/Support/TicketThread'
import { getUriWithOrg } from '@services/config/config'

export default function TicketPage(props: { params: Promise<{ ticketuuid: string }> }) {
  const { ticketuuid } = use(props.params)
  const { t } = useTranslation()
  const { org } = useClassApi()
  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-4 px-4 py-8">
      <Link href={getUriWithOrg(org?.slug, '/support')} className="text-sm text-neutral-500 underline">{t('support.back', 'All my tickets')}</Link>
      <TicketThread ticketUuid={ticketuuid} />
    </div>
  )
}
