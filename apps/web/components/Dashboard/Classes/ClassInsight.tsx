'use client'
import React from 'react'
import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { SectionCard, StatCard } from '@components/Dashboard/Shared/DashKit/DashKit'
import { getClassDashboard } from '@services/insight/insight'
import { useClassApi } from './useClassApi'

const formatDay = (iso: string) => new Date(iso).toLocaleDateString(undefined, { day: 'numeric', month: 'short' })

/** One class at a glance: who is in it, how attendance is trending, how much of the
    course is done, what waits for a grade, and which students are below the class rules. */
export default function ClassInsight({ classUuid }: { classUuid: string }) {
  const { t } = useTranslation()
  const { token, ready } = useClassApi()
  const { data } = useQuery({ queryKey: ['classes-area', 'dashboard', classUuid], queryFn: () => getClassDashboard(classUuid, token), enabled: ready })
  const none = t('insight.none', '—')
  return (
    <div className="flex flex-col gap-4" data-testid="class-insight">
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <StatCard icon={null} iconClass="bg-sky-50" label={t('insight.class.students', 'Active students')} value={data ? data.enrollment.active : null} />
        <StatCard icon={null} iconClass="bg-emerald-50" label={t('insight.class.completion', 'Lessons done')} value={data ? (data.completion_percent === null ? none : `${data.completion_percent}%`) : null} />
        <StatCard icon={null} iconClass="bg-amber-50" label={t('insight.class.backlog', 'Waiting for a grade')} value={data ? data.grading_backlog : null} />
        <StatCard icon={null} iconClass="bg-rose-50" label={t('insight.class.at_risk', 'Below class rules')} value={data ? data.at_risk_total : null} />
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <SectionCard title={t('insight.class.trend', 'Attendance, latest sessions')}>
          {!data ? <div className="h-24 animate-pulse rounded-xl bg-neutral-100" /> : data.attendance_trend.length === 0 ? (
            <p className="text-sm text-neutral-500">{t('insight.class.no_sessions', 'No session has been held and counted yet.')}</p>
          ) : (
            <ul className="flex items-end gap-2" aria-label={t('insight.class.trend', 'Attendance, latest sessions')}>
              {data.attendance_trend.map((point) => (
                <li key={point.session_uuid} className="flex flex-1 flex-col items-center gap-1 text-xs text-neutral-500" title={point.title ?? undefined}>
                  <span className="tabular-nums">{point.percent === null ? none : `${Math.round(point.percent)}%`}</span>
                  <span className="w-full rounded bg-emerald-200" style={{ height: `${Math.max(4, point.percent ?? 0)}px` }} />
                  <span>{formatDay(point.starts_at)}</span>
                </li>
              ))}
            </ul>
          )}
        </SectionCard>
        <SectionCard title={t('insight.class.at_risk_title', 'Students to look at')} description={t('insight.class.at_risk_hint', 'Below the attendance or score rule they joined under. Students with nothing counted yet are not listed.')}>
          {!data ? <div className="h-24 animate-pulse rounded-xl bg-neutral-100" /> : data.at_risk.length === 0 ? (
            <p className="text-sm text-neutral-500">{t('insight.class.nobody_at_risk', 'Nobody is below the class rules.')}</p>
          ) : (
            <ul className="divide-y divide-neutral-100">
              {data.at_risk.map((student) => (
                <li key={student.user_id} className="py-2">
                  <p className="text-sm font-medium text-neutral-900" dir="auto">{student.name}</p>
                  {student.reasons.map((reason) => <p key={reason} className="text-xs text-neutral-500">{reason}</p>)}
                </li>
              ))}
              {data.at_risk_total > data.at_risk.length && (
                <li className="pt-2 text-xs text-neutral-500">{t('insight.class.more', '…and {{count}} more', { count: data.at_risk_total - data.at_risk.length })}</li>
              )}
            </ul>
          )}
        </SectionCard>
      </div>
    </div>
  )
}
