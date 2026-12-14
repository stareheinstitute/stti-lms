'use client'
import React, { useEffect, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { BTN_PRIMARY, BTN_SECONDARY_SM, Chip } from '@components/Dashboard/Shared/DashKit/DashKit'
import { useClassApi } from '@components/Dashboard/Classes/useClassApi'
import { ATTENDANCE_STATUSES, AttendanceStatus, getRoster, saveMarks } from '@services/attendance/attendance'

/**
 * The roster of one session: a row per student with one tap per status, built
 * for a phone held in a classroom. Nothing is saved until "Save"; the server
 * saves the whole list or none of it.
 */
export default function SessionRoster({ classUuid, sessionUuid, when }: { classUuid: string; sessionUuid: string; when?: string }) {
  const { t } = useTranslation()
  const { token, busy, change, ready } = useClassApi()
  const { data, error } = useQuery({
    queryKey: ['classes-area', 'roster', sessionUuid],
    queryFn: () => getRoster(classUuid, sessionUuid, token),
    enabled: ready,
  })
  const [choices, setChoices] = useState<Record<number, AttendanceStatus>>({})

  useEffect(() => {
    if (!data) return
    const known: Record<number, AttendanceStatus> = {}
    data.students.forEach((student) => student.status && (known[student.user_id] = student.status))
    setChoices(known)
  }, [data])

  if (error) return <p className="text-sm text-neutral-500">{t('attendance_area.cannot_mark')}</p>
  if (!data) return <div className="h-40 animate-pulse rounded-2xl bg-neutral-100" />
  if (data.cancelled) return <p className="text-sm text-neutral-500">{t('attendance_area.cancelled')}</p>

  const chosen = Object.keys(choices).length
  const save = () =>
    change(
      () => saveMarks(classUuid, sessionUuid, Object.entries(choices).map(([id, status]) => ({ user_id: Number(id), status })), token),
      t('classes_area.saved'),
    )
  const everyonePresent = () =>
    setChoices(Object.fromEntries(data.students.map((student) => [student.user_id, 'present' as AttendanceStatus])))

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-2 text-sm text-neutral-600">
        {when && <span className="font-semibold text-neutral-900">{when}</span>}
        <Chip tone="neutral">{t('attendance_area.marked_count', { done: chosen, total: data.students.length })}</Chip>
        <button type="button" onClick={everyonePresent} className={BTN_SECONDARY_SM}>
          {t('attendance_area.everyone_present')}
        </button>
      </div>
      <ul className="divide-y divide-neutral-100 rounded-2xl border border-neutral-200 bg-white">
        {data.students.map((student) => (
          <li key={student.user_id} className="flex flex-col gap-2 px-4 py-3 sm:flex-row sm:items-center">
            <span className="min-w-0 flex-1 truncate text-sm font-semibold text-neutral-900">{student.name}</span>
            <div role="radiogroup" aria-label={student.name} className="grid grid-cols-4 gap-1.5 sm:w-96">
              {ATTENDANCE_STATUSES.map((status) => (
                <button
                  key={status}
                  type="button"
                  role="radio"
                  aria-checked={choices[student.user_id] === status}
                  onClick={() => setChoices({ ...choices, [student.user_id]: status })}
                  className={`min-h-11 rounded-lg border px-2 text-xs font-semibold ${
                    choices[student.user_id] === status
                      ? 'border-neutral-900 bg-neutral-900 text-white'
                      : 'border-neutral-200 bg-white text-neutral-700'
                  }`}
                >
                  {t(`attendance_area.status.${status}`)}
                </button>
              ))}
            </div>
          </li>
        ))}
        {data.students.length === 0 && <li className="px-4 py-6 text-sm text-neutral-500">{t('attendance_area.no_students')}</li>}
      </ul>
      <div className="sticky bottom-3">
        <button type="button" disabled={busy || chosen === 0} onClick={save} className={`${BTN_PRIMARY} w-full sm:w-auto`}>
          {t('classes_area.save')}
        </button>
      </div>
    </div>
  )
}
