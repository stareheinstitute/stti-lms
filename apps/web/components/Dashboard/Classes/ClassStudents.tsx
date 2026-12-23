'use client'
import React, { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { BTN_PRIMARY, BTN_SECONDARY_SM, Chip, INPUT, SectionCard, TEXTAREA } from '@components/Dashboard/Shared/DashKit/DashKit'
import {
  AddResult,
  ClassDetail,
  EnrollmentStatus,
  addStudents,
  importStudents,
  setRepresentative,
  setStudentStatus,
} from '@services/classes/classes'
import { useClassApi } from './useClassApi'

const STATUSES: EnrollmentStatus[] = ['active', 'completed', 'withdrawn', 'alumni']

/** The roster: add by address or CSV, change status, appoint representatives. */
export default function ClassStudents({ klass }: { klass: ClassDetail }) {
  const { t } = useTranslation()
  const { token, busy, change } = useClassApi()
  const [addresses, setAddresses] = useState('')
  const [results, setResults] = useState<AddResult[]>([])

  const add = async (event: React.FormEvent) => {
    event.preventDefault()
    const emails = addresses.split(/[\s,;]+/).filter(Boolean)
    if (emails.length === 0) return
    const outcome = await change(() => addStudents(klass.class_uuid, emails, token))
    if (outcome) {
      setResults(outcome)
      setAddresses('')
    }
  }

  const upload = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const input = event.target
    const file = input.files?.[0]
    if (!file) return
    const csv = await file.text()
    input.value = ''
    const outcome = await change(() => importStudents(klass.class_uuid, csv, token))
    if (outcome) setResults(outcome)
  }

  return (
    <>
      <SectionCard title={t('classes_area.students.add')} description={t('classes_area.students.add_hint')}>
        <form onSubmit={add} className="flex flex-col gap-3">
          <textarea className={TEXTAREA} rows={3} value={addresses} onChange={(e) => setAddresses(e.target.value)} aria-label={t('classes_area.students.add')} />
          <div className="flex flex-wrap items-center justify-between gap-3">
            <label className="text-sm text-neutral-600">
              {t('classes_area.students.csv')}{' '}
              <input type="file" accept=".csv,text/csv" disabled={busy} onChange={upload} className="text-sm" />
            </label>
            <button type="submit" disabled={busy || !addresses.trim()} className={BTN_PRIMARY}>{t('classes_area.add')}</button>
          </div>
        </form>
        {results.length > 0 && (
          <ul className="mt-3 space-y-1 text-sm">
            {results.map((r) => (
              <li key={r.email} className={r.result === 'added' ? 'text-teal-700' : 'text-neutral-600'}>
                {r.email}: {r.reason || t(`classes_area.students.results.${r.result}`)}
              </li>
            ))}
          </ul>
        )}
      </SectionCard>

      <SectionCard title={t('classes_area.classes.students', { count: klass.student_count })}>
        {!klass.students?.length && <p className="text-sm text-neutral-500">{t('classes_area.students.empty')}</p>}
        <ul className="divide-y divide-neutral-100">
          {klass.students?.map((student) => (
            <li key={student.id} className="flex flex-wrap items-center gap-3 py-3">
              <span className="min-w-0 flex-1">
                <span className="block truncate text-sm font-semibold text-neutral-900">{student.name}</span>
                <span className="block truncate text-xs text-neutral-500">{student.email}</span>
              </span>
              {student.is_rep && <Chip tone="teal">{t('classes_area.students.rep')}</Chip>}
              {student.status === 'active' && (
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => change(() => setRepresentative(klass.class_uuid, student.id, !student.is_rep, token))}
                  className={BTN_SECONDARY_SM}
                >
                  {student.is_rep ? t('classes_area.students.remove_rep') : t('classes_area.students.make_rep')}
                </button>
              )}
              <select
                className={`${INPUT} w-36`}
                value={student.status}
                disabled={busy}
                aria-label={t('classes_area.students.status_of', { name: student.name })}
                onChange={(e) =>
                  change(() => setStudentStatus(klass.class_uuid, student.id, e.target.value as EnrollmentStatus, token))
                }
              >
                {STATUSES.map((status) => (
                  <option key={status} value={status}>{t(`classes_area.enrollment.${status}`)}</option>
                ))}
              </select>
            </li>
          ))}
        </ul>
      </SectionCard>
    </>
  )
}
