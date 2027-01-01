'use client'
import React, { use } from 'react'
import { useTranslation } from 'react-i18next'
import { useQuery } from '@tanstack/react-query'
import { DashPageHeader } from '@components/Dashboard/Shared/DashKit/DashKit'
import { useClassApi } from '@components/Dashboard/Classes/useClassApi'
import ClassGradebook from '@components/Dashboard/Classes/ClassGradebook'
import ClassInsight from '@components/Dashboard/Classes/ClassInsight'
import { getClass } from '@services/classes/classes'

export default function ClassGradebookPage(props: { params: Promise<{ classuuid: string }> }) {
  const { classuuid } = use(props.params)
  const { t } = useTranslation()
  const { token, ready } = useClassApi()
  const { data: klass } = useQuery({ queryKey: ['classes-area', 'class', classuuid], queryFn: () => getClass(classuuid, token), enabled: ready })
  const title = t('insight.gradebook.page_title', 'Gradebook and insight')
  return (
    <div className="flex w-full min-w-0 flex-col gap-5 px-4 pb-10 sm:px-10">
      <DashPageHeader
        breadcrumbs={[
          { label: t('classes_area.classes.title'), href: '/dash/classes' },
          { label: klass?.name ?? '…', href: `/dash/classes/${classuuid}` },
          { label: title, href: `/dash/classes/${classuuid}/gradebook` },
        ]}
        title={klass ? `${klass.name} · ${title}` : title}
      />
      <ClassInsight classUuid={classuuid} />
      <ClassGradebook classUuid={classuuid} />
    </div>
  )
}
