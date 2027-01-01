'use client'
import React from 'react'
import Link from 'next/link'
import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { useClassApi } from '@components/Dashboard/Classes/useClassApi'
import { SectionCard, StatCard } from '@components/Dashboard/Shared/DashKit/DashKit'
import { getOrgDashboard } from '@services/insight/insight'

/** The institute's classes at a glance: an administrator sees every class and the
    institute's totals, a teacher only the classes they run. Says nothing when
    there are no classes to show. */
export default function InstituteOverview() {
  const { t } = useTranslation()
  const { orgId, token, ready } = useClassApi()
  const { data } = useQuery({ queryKey: ['classes-area', 'org-dashboard', orgId], queryFn: () => getOrgDashboard(orgId, token), enabled: ready, retry: false })
  if (!data || data.empty) return null
  return (
    <SectionCard title={t('insight.org.title', 'Classes at a glance')} description={t('insight.org.hint', 'Numbers refresh within five minutes.')}>
      {data.totals && (
        <div className="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
          <StatCard icon={null} iconClass="bg-sky-50" label={t('insight.org.students', 'Active students')} value={data.totals.active_students} />
          <StatCard icon={null} iconClass="bg-emerald-50" label={t('insight.org.certificates', 'Certificates issued')} value={data.totals.certificates_issued} />
          <StatCard icon={null} iconClass="bg-amber-50" label={t('insight.class.backlog', 'Waiting for a grade')} value={data.grading_backlog} />
          <StatCard icon={null} iconClass="bg-rose-50" label={t('insight.class.at_risk', 'Below class rules')} value={data.at_risk_total} />
        </div>
      )}
      <ul className="divide-y divide-neutral-100">
        {data.classes.map((klass) => (
          <li key={klass.class_uuid}>
            <Link href={`/dash/classes/${klass.class_uuid}/gradebook`} className="flex flex-wrap items-center justify-between gap-2 py-2 text-sm hover:bg-neutral-50">
              <span className="font-medium text-neutral-900" dir="auto">{klass.name}</span>
              <span className="text-xs text-neutral-500">
                {t('insight.org.row', '{{students}} students · {{backlog}} to grade · {{risk}} below rules', { students: klass.active_students, backlog: klass.grading_backlog, risk: klass.at_risk_total })}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </SectionCard>
  )
}
