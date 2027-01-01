'use client'
import React from 'react'
import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { useClassApi } from '@components/Dashboard/Classes/useClassApi'
import Checklist from '@components/Graduation/Checklist'
import { getUriWithOrg } from '@services/config/config'
import { listClasses } from '@services/classes/classes'
import { getMyChecklist } from '@services/graduation/graduation'

function ClassChecklist({ classUuid, name, orgslug }: { classUuid: string; name: string; orgslug: string }) {
  const { token, ready } = useClassApi()
  const { data } = useQuery({
    queryKey: ['classes-area', 'my-checklist', classUuid],
    queryFn: () => getMyChecklist(classUuid, token),
    enabled: ready,
  })
  return (
    <section className="rounded-2xl border border-neutral-200 bg-white p-5">
      <h2 className="mb-2 text-lg font-semibold text-neutral-900" dir="auto">{name}</h2>
      {data ? (
        <Checklist checklist={data} certificateHref={(uuid) => getUriWithOrg(orgslug, `/certificates/${uuid}/verify`)} />
      ) : (
        <div className="h-24 animate-pulse rounded-xl bg-neutral-100" />
      )}
    </section>
  )
}

/** A student's graduation checklist in every class of a course they are in. */
export default function MyGraduationPage() {
  const { t } = useTranslation()
  const { org, orgId, token, ready } = useClassApi()
  const { data: classes } = useQuery({
    queryKey: ['classes-area', 'my-graduation-classes', orgId],
    queryFn: () => listClasses(orgId, token),
    enabled: ready,
  })
  const mine = (classes ?? []).filter(
    (klass) => klass.target.kind === 'course' && (klass.my_status === 'active' || klass.my_status === 'completed'),
  )
  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-6 px-4 py-8">
      <h1 className="text-2xl font-bold text-neutral-900">{t('graduation.title', 'Graduation')}</h1>
      {!classes && <div className="h-32 animate-pulse rounded-2xl bg-neutral-100" />}
      {classes && mine.length === 0 && (
        <p className="text-sm text-neutral-500">{t('graduation.no_classes', 'You are not in a class with graduation requirements.')}</p>
      )}
      {mine.map((klass) => (
        <ClassChecklist key={klass.class_uuid} classUuid={klass.class_uuid} name={`${klass.name} · ${klass.target.name}`} orgslug={org?.slug} />
      ))}
    </div>
  )
}
