'use client'

import React from 'react'
import { useTranslation } from 'react-i18next'
import { ClipboardText } from '@/lib/icons'
import { formatResult, type RequiredWorkSummary } from '@/lib/assessment/requirements'

/**
 * "Your course result": the weighted average of the required mini projects.
 * Quizzes are practice and never counted, which the card says so nobody asks.
 * Hidden for courses that have no required work.
 */
export default function CourseResultCard({ summary }: { summary: RequiredWorkSummary | null }) {
  const { t } = useTranslation()
  if (!summary || summary.items.length === 0) return null
  const projects = summary.items.filter((item) => item.counts_toward_result)
  const result = formatResult(summary.course_result)
  const handedIn = summary.items.filter((item) => item.handed_in).length

  return (
    <section
      data-testid="course-result-card"
      className="rounded-2xl border border-neutral-200 bg-white p-4 sm:p-5"
    >
      <div className="flex items-start gap-3">
        <span className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-emerald-50 text-emerald-600">
          <ClipboardText size={18} />
        </span>
        <div className="min-w-0 flex-1">
          <h2 className="text-sm font-semibold text-neutral-900">{t('course.required.result_title', 'Your course result')}</h2>
          <p className="mt-0.5 text-2xl font-semibold tabular-nums text-neutral-900" data-testid="course-result-value">
            {result ?? t('course.required.result_none', 'Not available yet')}
          </p>
          <p className="mt-1 text-xs leading-relaxed text-neutral-500">
            {t('course.required.result_explainer', 'Counted from your mini projects. Quizzes are practice and are not part of it.')}
          </p>
        </div>
      </div>
      <ul className="mt-4 divide-y divide-neutral-100 text-sm">
        {summary.items.map((item) => (
          <li key={item.activity_uuid} className="flex items-center justify-between gap-3 py-2">
            <span className="min-w-0 truncate text-neutral-800" dir="auto">{item.name}</span>
            <span className="flex shrink-0 items-center gap-2 text-xs text-neutral-500">
              {item.counts_toward_result ? (
                <span>{t('course.required.weight', { defaultValue: 'Weight {{weight}}', weight: item.weight })}</span>
              ) : (
                <span>{t('course.required.practice', 'Practice')}</span>
              )}
              <span className={item.handed_in ? 'font-semibold text-emerald-700' : 'font-semibold text-amber-700'}>
                {item.handed_in ? t('course.required.handed_in', 'Handed in') : t('course.required.to_do', 'To hand in')}
              </span>
            </span>
          </li>
        ))}
      </ul>
      <p className="mt-3 text-xs text-neutral-400">
        {t('course.required.progress', { defaultValue: '{{done}} of {{total}} required exercises handed in', done: handedIn, total: summary.items.length })}
        {projects.length === 0 ? ` · ${t('course.required.no_projects', 'no mini project counts yet')}` : ''}
      </p>
    </section>
  )
}
