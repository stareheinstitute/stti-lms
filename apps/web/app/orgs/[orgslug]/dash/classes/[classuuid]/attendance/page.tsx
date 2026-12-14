'use client'
import React, { use } from 'react'
import { useTranslation } from 'react-i18next'
import { useQuery } from '@tanstack/react-query'
import { DashPageHeader } from '@components/Dashboard/Shared/DashKit/DashKit'
import { useClassApi } from '@components/Dashboard/Classes/useClassApi'
import ClassAttendanceReport from '@components/Dashboard/Attendance/ClassAttendanceReport'
import { getClass } from '@services/classes/classes'

export default function ClassAttendancePage(props: { params: Promise<{ classuuid: string }> }) {
  const { classuuid } = use(props.params)
  const { t } = useTranslation()
  const { token, ready } = useClassApi()
  const { data: klass } = useQuery({
    queryKey: ['classes-area', 'class', classuuid],
    queryFn: () => getClass(classuuid, token),
    enabled: ready,
  })

  return (
    <div className="flex w-full min-w-0 flex-col gap-5 px-4 pb-10 sm:px-10">
      <DashPageHeader
        breadcrumbs={[
          { label: t('classes_area.classes.title'), href: '/dash/classes' },
          { label: klass?.name ?? '…', href: `/dash/classes/${classuuid}` },
          { label: t('attendance_area.title'), href: `/dash/classes/${classuuid}/attendance` },
        ]}
        title={klass ? `${klass.name} · ${t('attendance_area.title')}` : t('attendance_area.title')}
      />
      <ClassAttendanceReport classUuid={classuuid} />
    </div>
  )
}
