'use client'

import React from 'react'
import { useTranslation } from 'react-i18next'
import { useQuery } from '@tanstack/react-query'
import { ChartBar } from '@/lib/icons'
import { useCourse } from '@components/Contexts/CourseContext'
import { useLHSession } from '@components/Contexts/LHSessionContext'
import { Chip, EmptyState, SectionCard } from '@components/Dashboard/Shared/DashKit/DashKit'
import { EditorPage, EditorSkeleton } from '../courseEditorUi'
import { queryKeys } from '@/lib/query/keys'
import { getCourseResults } from '@services/assessment/requiredWork'
import { formatResult } from '@/lib/assessment/requirements'

/**
 * Staff gradebook for one course: each enrolled learner's required work
 * handed in, what is still locked for them, exercises staff released them
 * from, and the course result. Only required mini projects count toward the
 * result; quizzes are practice and show only as handed in.
 */
export default function EditCourseResults() {
  const { t } = useTranslation()
  const session = useLHSession() as any
  const accessToken = session?.data?.tokens?.access_token
  const course = useCourse() as any
  const courseUuid: string | undefined = course?.courseStructure?.course_uuid

  const { data, isLoading } = useQuery({
    queryKey: queryKeys.assessment.courseResults(courseUuid ?? ''),
    queryFn: async () => (await getCourseResults(courseUuid as string, accessToken)).data,
    enabled: !!courseUuid && !!accessToken,
    staleTime: 30_000,
  })

  if (isLoading || !data) {
    return (
      <EditorPage>
        <EditorSkeleton sections={1} />
      </EditorPage>
    )
  }

  const nothingRequired = data.required.length === 0
  return (
    <EditorPage width="wide">
      <SectionCard
        icon={<ChartBar size={18} className="text-violet-600" />}
        title={t('assessment.results.title', 'Course results')}
        description={t(
          'assessment.results.description',
          'Required exercises and mini projects handed in, and the course result from graded required projects.'
        )}
      >
        {nothingRequired && (
          <p className="mb-3 text-sm text-amber-700" data-testid="results-nothing-required">
            {t('assessment.results.nothing_required', 'No exercise or project is marked required yet, so every learner counts as complete.')}
          </p>
        )}
        {data.learners.length === 0 ? (
          <EmptyState
            icon={<ChartBar size={22} />}
            title={t('assessment.results.empty_title', 'No learners yet')}
            description={t('assessment.results.empty_description', 'Learners appear here once they enrol in the course.')}
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm" data-testid="results-table">
              <thead>
                <tr className="border-b border-neutral-200 text-start text-xs text-neutral-500">
                  <th className="py-2 text-start font-medium">{t('assessment.results.learner', 'Learner')}</th>
                  <th className="py-2 text-start font-medium">{t('assessment.results.handed_in', 'Required handed in')}</th>
                  <th className="py-2 text-start font-medium">{t('assessment.results.locked', 'Locked')}</th>
                  <th className="py-2 text-start font-medium">{t('assessment.results.released', 'Released')}</th>
                  <th className="py-2 text-start font-medium">{t('assessment.results.result', 'Course result')}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-neutral-100">
                {data.learners.map((row) => (
                  <tr key={row.user_id}>
                    <td className="py-2.5 font-medium text-neutral-900">{row.name}</td>
                    <td className="py-2.5">{`${row.required_handed_in}/${row.required_total}`}</td>
                    <td className="py-2.5">
                      {row.locked > 0 ? <Chip tone="amber">{row.locked}</Chip> : <span className="text-neutral-400">0</span>}
                    </td>
                    <td className="py-2.5">{row.released_activity_uuids.length || '–'}</td>
                    <td className="py-2.5">
                      {formatResult(row.course_result) ?? (
                        <span className="text-neutral-400">{t('assessment.results.no_result', 'Not graded yet')}</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>
    </EditorPage>
  )
}
