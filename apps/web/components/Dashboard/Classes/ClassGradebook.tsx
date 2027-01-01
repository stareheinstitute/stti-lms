'use client'
import React, { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import toast from 'react-hot-toast'
import { BTN_SECONDARY_SM, SectionCard } from '@components/Dashboard/Shared/DashKit/DashKit'
import CellView from '@components/Insight/CellView'
import { GRADEBOOK_PAGE_SIZE, downloadGradebookCsv, getGradebook } from '@services/insight/insight'
import { getErrorMessage } from '@services/utils/ts/errorMessage'
import { useClassApi } from './useClassApi'

/**
 * Every student of the class against every assignment. A score appears only for
 * graded work; work handed in but not graded is marked so staff can see what is
 * holding a total back. The overall score is the weighted result of the required
 * projects that are graded, and reads "No score" until one is.
 */
export default function ClassGradebook({ classUuid }: { classUuid: string }) {
  const { t } = useTranslation()
  const { token, ready } = useClassApi()
  const [offset, setOffset] = useState(0)
  const { data } = useQuery({
    queryKey: ['classes-area', 'gradebook', classUuid, offset],
    queryFn: () => getGradebook(classUuid, offset, token),
    enabled: ready,
  })

  const exportCsv = async () => {
    try { await downloadGradebookCsv(classUuid, token) } catch (error) { toast.error(getErrorMessage((error as any)?.detail, t('classes_area.error'))) }
  }

  if (data && !data.applies) {
    return (
      <SectionCard title={t('insight.gradebook.title', 'Gradebook')}>
        <p className="text-sm text-neutral-500">{t('insight.gradebook.path_class', 'This class follows a path, so there is no single gradebook.')}</p>
      </SectionCard>
    )
  }
  const columns = data?.columns ?? []
  const students = data?.students ?? []
  return (
    <SectionCard
      title={t('insight.gradebook.title', 'Gradebook')}
      description={t('insight.gradebook.hint', 'The overall score counts only required projects that have been graded. Quizzes are practice and never count.')}
      actions={<button type="button" className={BTN_SECONDARY_SM} onClick={exportCsv}>{t('insight.gradebook.export', 'Export CSV')}</button>}
      bodyClassName="p-0"
    >
      {!data ? (
        <div className="m-5 h-32 animate-pulse rounded-xl bg-neutral-100" />
      ) : students.length === 0 ? (
        <p className="p-5 text-sm text-neutral-500">{t('insight.gradebook.no_students', 'No students are in this class yet.')}</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm" data-testid="gradebook-table">
            <thead>
              <tr className="border-b border-neutral-100 text-start text-xs text-neutral-500">
                <th className="px-4 py-2 text-start font-medium">{t('insight.gradebook.student', 'Student')}</th>
                <th className="px-4 py-2 text-start font-medium">{t('insight.gradebook.overall', 'Overall')}</th>
                {columns.map((column) => (
                  <th key={column.activity_uuid} className="px-4 py-2 text-start font-medium" title={column.counts_toward_overall ? t('insight.gradebook.counts', 'Counts toward the overall score') : undefined}>
                    <span dir="auto">{column.name}</span>
                    {column.counts_toward_overall && <span className="ms-1 text-neutral-400">×{column.weight}</span>}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-neutral-100">
              {students.map((row) => (
                <tr key={row.user_id}>
                  <td className="px-4 py-2 font-medium text-neutral-900" dir="auto">{row.name}</td>
                  <td className="px-4 py-2 tabular-nums font-semibold">
                    {row.overall === null ? <span className="font-normal text-neutral-400">{t('insight.cell.not_handed_in', 'No score')}</span> : `${row.overall.toFixed(1)}%`}
                  </td>
                  {columns.map((column) => (
                    <td key={column.activity_uuid} className="px-4 py-2"><CellView cell={row.cells[column.activity_uuid]} /></td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {data && data.total > GRADEBOOK_PAGE_SIZE && (
        <div className="flex items-center justify-between border-t border-neutral-100 px-4 py-3 text-sm text-neutral-500">
          <span>{t('insight.gradebook.showing', '{{from}}–{{to}} of {{total}}', { from: offset + 1, to: Math.min(offset + GRADEBOOK_PAGE_SIZE, data.total), total: data.total })}</span>
          <span className="flex gap-2">
            <button type="button" className={BTN_SECONDARY_SM} disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - GRADEBOOK_PAGE_SIZE))}>{t('common.previous', 'Previous')}</button>
            <button type="button" className={BTN_SECONDARY_SM} disabled={offset + GRADEBOOK_PAGE_SIZE >= data.total} onClick={() => setOffset(offset + GRADEBOOK_PAGE_SIZE)}>{t('common.next', 'Next')}</button>
          </span>
        </div>
      )}
    </SectionCard>
  )
}
