'use client'
import React from 'react'
import { useTranslation } from 'react-i18next'
import { Cell } from '@services/insight/insight'

/** One score cell. A score is shown only for graded work; every other state is
    said in words, never as a zero. */
export default function CellView({ cell }: { cell: Cell | undefined }) {
  const { t } = useTranslation()
  if (!cell || cell.state === 'not_handed_in') return <span className="text-neutral-400">{t('insight.cell.not_handed_in', 'No score')}</span>
  if (cell.state === 'awaiting_grading') return <span className="text-amber-700">{t('insight.cell.awaiting_grading', 'Awaiting grade')}</span>
  if (cell.state === 'formative') return <span className="text-neutral-500">{t('insight.cell.formative', 'Not graded')}</span>
  return (
    <span className="tabular-nums font-medium text-neutral-900">
      {cell.percent === null ? t('insight.cell.not_handed_in', 'No score') : `${cell.percent.toFixed(1)}%`}
      {cell.late && <span className="ms-1 text-xs font-normal text-rose-600">{t('insight.cell.late', 'late')}</span>}
    </span>
  )
}
