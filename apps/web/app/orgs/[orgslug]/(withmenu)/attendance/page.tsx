'use client'
import React from 'react'
import Link from 'next/link'
import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { Chip } from '@components/Dashboard/Shared/DashKit/DashKit'
import { useClassApi } from '@components/Dashboard/Classes/useClassApi'
import { AttendanceStatus, getMyAttendance } from '@services/attendance/attendance'

const TONE: Record<AttendanceStatus, 'emerald' | 'amber' | 'rose' | 'sky'> = {
  present: 'emerald', late: 'amber', absent: 'rose', excused: 'sky',
}

/** A student's own attendance in each class: the rate, and every session with its mark. */
export default function MyAttendancePage() {
  const { t, i18n } = useTranslation()
  const { token, orgId, ready } = useClassApi()
  const { data } = useQuery({
    queryKey: ['classes-area', 'my-attendance', orgId],
    queryFn: () => getMyAttendance(orgId, token),
    enabled: ready,
  })
  const day = new Intl.DateTimeFormat(i18n.language, { weekday: 'short', day: 'numeric', month: 'short' })

  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-6 px-4 py-8">
      <h1 className="text-2xl font-bold text-neutral-900">{t('attendance_area.mine_title')}</h1>
      {!data && <div className="h-32 animate-pulse rounded-2xl bg-neutral-100" />}
      {data?.length === 0 && <p className="text-sm text-neutral-500">{t('attendance_area.no_classes')}</p>}
      {data?.map((klass) => (
        <section key={klass.class_uuid} className="rounded-2xl border border-neutral-200 bg-white p-5">
          <div className="flex items-baseline justify-between gap-3">
            <h2 className="text-lg font-semibold text-neutral-900">{klass.class_name}</h2>
            <span className="text-2xl font-bold tabular-nums">
              {klass.summary.percent === null ? t('attendance_area.not_available') : `${Math.round(klass.summary.percent)}%`}
            </span>
          </div>
          <p className="mt-1 text-xs text-neutral-500">
            {t('attendance_area.totals', { attended: klass.summary.attended, absent: klass.summary.absent })}
          </p>
          {klass.markable.map((session) => (
            <Link
              key={session.session_uuid}
              href={`/attendance/mark/${klass.class_uuid}/${session.session_uuid}?when=${encodeURIComponent(day.format(new Date(session.starts_at)))}`}
              className="mt-3 inline-block rounded-lg bg-neutral-900 px-3 py-2 text-sm font-semibold text-white"
            >
              {t('attendance_area.mark_today')}
            </Link>
          ))}
          <ul className="mt-3 divide-y divide-neutral-100">
            {klass.sessions.filter((s) => s.counts && !s.cancelled && new Date(s.starts_at) <= new Date()).map((session) => (
              <li key={session.session_uuid} className="flex items-center justify-between py-2 text-sm">
                <span>{day.format(new Date(session.starts_at))}{session.title ? ` · ${session.title}` : ''}</span>
                {session.status ? (
                  <Chip tone={TONE[session.status]}>{t(`attendance_area.status.${session.status}`)}</Chip>
                ) : (
                  <span className="text-xs text-neutral-400">{t('attendance_area.not_marked')}</span>
                )}
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  )
}
