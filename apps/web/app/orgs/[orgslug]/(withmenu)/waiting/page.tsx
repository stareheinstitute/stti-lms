'use client'
import React, { use } from 'react'
import Link from 'next/link'
import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { useClassApi } from '@components/Dashboard/Classes/useClassApi'
import { getUriWithOrg } from '@services/config/config'
import { myJoinRequest } from '@services/classes/classes'

/** What someone sees between asking to join and an administrator's answer. */
export default function WaitingPage(props: { params: Promise<{ orgslug: string }> }) {
  const { orgslug } = use(props.params)
  const { t } = useTranslation()
  const { org, orgId, token, ready } = useClassApi()
  const { data } = useQuery({
    queryKey: ['classes-area', 'my-join-request', orgId],
    queryFn: () => myJoinRequest(orgId, token),
    enabled: ready,
  })
  const state = data?.status ?? 'none'

  return (
    <div className="mx-auto max-w-md px-4 py-20 text-center">
      <h1 className="text-xl font-bold text-neutral-900">
        {t(`classes_area.waiting.${state}.title`, { institute: org?.name })}
      </h1>
      <p className="mt-2 text-sm text-neutral-500">{t(`classes_area.waiting.${state}.body`)}</p>
      {state === 'rejected' && data?.reason && <p className="mt-3 text-sm text-neutral-700">{data.reason}</p>}
      <Link href={getUriWithOrg(orgslug, '/')} className="mt-6 inline-block text-sm font-semibold text-neutral-900 underline">
        {t('common.home')}
      </Link>
    </div>
  )
}
