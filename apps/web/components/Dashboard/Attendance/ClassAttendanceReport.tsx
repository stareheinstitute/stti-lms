'use client'
import React, { useState } from 'react'
import Link from 'next/link'
import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { BTN_SECONDARY_SM } from '@components/Dashboard/Shared/DashKit/DashKit'
import { useClassApi } from '@components/Dashboard/Classes/useClassApi'
import { AttendanceStatus, downloadClassReport, getClassSummary } from '@services/attendance/attendance'

const LETTER: Record<AttendanceStatus, string> = { present: 'P', late: 'L', absent: 'A', excused: 'E' }

/**
 * Every student against every counted session, paged. Controls carry
 * `print:hidden` so a printed copy is just the table; the header row repeats
 * on each printed page.
 */
export default function ClassAttendanceReport({ classUuid }: { classUuid: string }) {
  const { t, i18n } = useTranslation()
  const { token, change, busy, ready } = useClassApi()
  const [page, setPage] = useState(1)
  const { data } = useQuery({
    queryKey: ['classes-area', 'attendance-summary', classUuid, page],
    queryFn: () => getClassSummary(classUuid, page, token),
    enabled: ready,
  })
  if (!data) return <div className="h-40 animate-pulse rounded-2xl bg-neutral-100" />
  const pages = Math.max(1, Math.ceil(data.total / data.page_size))
  const day = new Intl.DateTimeFormat(i18n.language, { day: 'numeric', month: 'short' })

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-2 print:hidden">
        <button type="button" disabled={busy} onClick={() => change(() => downloadClassReport(classUuid, token))} className={BTN_SECONDARY_SM}>
          {t('attendance_area.download_csv')}
        </button>
        <button type="button" onClick={() => window.print()} className={BTN_SECONDARY_SM}>
          {t('attendance_area.print')}
        </button>
        <span className="text-xs text-neutral-500">{t('attendance_area.legend')}</span>
      </div>
      <div className="overflow-x-auto rounded-2xl border border-neutral-200 bg-white print:overflow-visible print:border-0">
        <table className="w-full min-w-max text-sm">
          <thead className="table-header-group bg-neutral-50 text-xs text-neutral-600">
            <tr>
              <th className="px-3 py-2 text-start">{t('attendance_area.student')}</th>
              <th className="px-3 py-2 text-end">{t('attendance_area.rate')}</th>
              {data.sessions.map((session) => (
                <th key={session.session_uuid} className="px-2 py-2 text-center font-semibold">
                  <Link href={`/dash/classes/${classUuid}/attendance/${session.session_uuid}?when=${encodeURIComponent(day.format(new Date(session.starts_at)))}`} className="underline-offset-2 hover:underline print:no-underline">
                    {day.format(new Date(session.starts_at))}
                  </Link>
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-neutral-100">
            {data.students.map((student) => (
              <tr key={student.user_id} className="break-inside-avoid">
                <td className="px-3 py-2 font-semibold text-neutral-900">{student.name}</td>
                <td className="px-3 py-2 text-end tabular-nums">
                  {student.summary.percent === null ? t('attendance_area.not_available') : `${Math.round(student.summary.percent)}%`}
                  {student.summary.unmarked > 0 && (
                    <span className="ms-2 text-xs text-amber-700">{t('attendance_area.unmarked_count', { count: student.summary.unmarked })}</span>
                  )}
                </td>
                {data.sessions.map((session) => (
                  <td key={session.session_uuid} className="px-2 py-2 text-center text-xs">
                    {student.marks[String(session.id)] ? LETTER[student.marks[String(session.id)]] : '·'}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {pages > 1 && (
        <div className="flex items-center gap-2 print:hidden">
          <button type="button" disabled={page <= 1} onClick={() => setPage(page - 1)} className={BTN_SECONDARY_SM}>{t('attendance_area.previous')}</button>
          <span className="text-xs text-neutral-500">{page} / {pages}</span>
          <button type="button" disabled={page >= pages} onClick={() => setPage(page + 1)} className={BTN_SECONDARY_SM}>{t('attendance_area.next')}</button>
        </div>
      )}
    </div>
  )
}
