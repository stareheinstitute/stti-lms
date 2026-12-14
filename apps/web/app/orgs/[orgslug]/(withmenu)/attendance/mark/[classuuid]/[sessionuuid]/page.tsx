'use client'
import React, { use } from 'react'
import { useSearchParams } from 'next/navigation'
import { useTranslation } from 'react-i18next'
import SessionRoster from '@components/Dashboard/Attendance/SessionRoster'

/** Where a class representative marks today's session. */
export default function RepresentativeMarkPage(props: { params: Promise<{ classuuid: string; sessionuuid: string }> }) {
  const { classuuid, sessionuuid } = use(props.params)
  const { t } = useTranslation()
  const when = useSearchParams()?.get('when') ?? undefined

  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-4 px-4 py-8">
      <h1 className="text-2xl font-bold text-neutral-900">{t('attendance_area.mark_title')}</h1>
      <SessionRoster classUuid={classuuid} sessionUuid={sessionuuid} when={when} />
    </div>
  )
}
