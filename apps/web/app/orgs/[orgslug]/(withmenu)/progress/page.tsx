'use client'
import React from 'react'
import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { useClassApi } from '@components/Dashboard/Classes/useClassApi'
import CellView from '@components/Insight/CellView'
import { ClassProgress, getMyProgress } from '@services/insight/insight'

function ProgressCard({ progress }: { progress: ClassProgress }) {
  const { t } = useTranslation()
  return (
    <section className="rounded-2xl border border-neutral-200 bg-white p-5" data-testid="class-progress">
      <h2 className="text-lg font-semibold text-neutral-900" dir="auto">{progress.class_name} · {progress.course_name}</h2>
      <p className="mt-1 text-sm text-neutral-500">{t('insight.progress.overall', 'Overall score')}</p>
      <p className="text-3xl font-bold tabular-nums text-neutral-900">
        {progress.overall === null ? <span className="text-xl font-medium text-neutral-400">{t('insight.cell.not_handed_in', 'No score')}</span> : `${progress.overall.toFixed(1)}%`}
      </p>
      <p className="mt-1 text-xs text-neutral-500">{t('insight.progress.hint', 'Only graded required projects count. Work still waiting for a grade is left out until it is graded.')}</p>
      <ul className="mt-4 divide-y divide-neutral-100">
        {progress.columns.map((column) => (
          <li key={column.activity_uuid} className="flex items-center justify-between gap-3 py-2 text-sm">
            <span className="min-w-0 truncate text-neutral-800" dir="auto">{column.name}</span>
            <CellView cell={progress.cells[column.activity_uuid]} />
          </li>
        ))}
      </ul>
      {progress.mastery.length > 0 && (
        <div className="mt-5">
          <h3 className="text-sm font-semibold text-neutral-900">{t('insight.progress.mastery', 'Skills from peer review')}</h3>
          <ul className="mt-2 flex flex-col gap-2">
            {progress.mastery.map((skill) => (
              <li key={skill.name} className="text-sm">
                <div className="flex justify-between"><span dir="auto">{skill.name}</span><span className="tabular-nums">{skill.percent.toFixed(0)}%</span></div>
                <div className="mt-1 h-1.5 rounded bg-neutral-100"><div className="h-1.5 rounded bg-emerald-400" style={{ width: `${skill.percent}%` }} /></div>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  )
}

/** A student's own progress in each class they are in. */
export default function MyProgressPage() {
  const { t } = useTranslation()
  const { orgId, token, ready } = useClassApi()
  const { data } = useQuery({ queryKey: ['classes-area', 'my-progress', orgId], queryFn: () => getMyProgress(orgId, token), enabled: ready })
  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-6 px-4 py-8">
      <h1 className="text-2xl font-bold text-neutral-900">{t('insight.progress.title', 'My progress')}</h1>
      {!data && <div className="h-32 animate-pulse rounded-2xl bg-neutral-100" />}
      {data && data.classes.length === 0 && <p className="text-sm text-neutral-500">{t('insight.progress.no_classes', 'You are not in a class yet.')}</p>}
      {data?.classes.map((progress) => <ProgressCard key={progress.class_uuid} progress={progress} />)}
    </div>
  )
}
