'use client'
import React, { use } from 'react'
import { useSearchParams } from 'next/navigation'
import { useTranslation } from 'react-i18next'
import { DashPageHeader } from '@components/Dashboard/Shared/DashKit/DashKit'
import SessionRoster from '@components/Dashboard/Attendance/SessionRoster'

export default function SessionAttendancePage(props: { params: Promise<{ classuuid: string; sessionuuid: string }> }) {
  const { classuuid, sessionuuid } = use(props.params)
  const { t } = useTranslation()
  const when = useSearchParams()?.get('when') ?? undefined

  return (
    <div className="flex w-full min-w-0 flex-col gap-5 px-4 pb-10 sm:px-10">
      <DashPageHeader
        breadcrumbs={[
          { label: t('classes_area.classes.title'), href: '/dash/classes' },
          { label: t('attendance_area.title'), href: `/dash/classes/${classuuid}/attendance` },
        ]}
        title={t('attendance_area.mark_title')}
      />
      <SessionRoster classUuid={classuuid} sessionUuid={sessionuuid} when={when} />
    </div>
  )
}
