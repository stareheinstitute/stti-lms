'use client'
import React from 'react'
import { useTranslation } from 'react-i18next'

/** A learner's progress through a course: a thin bar and "3 of 8 completed". */
export default function ProgressBar({ done, total, className = '' }: { done: number; total: number; className?: string }) {
  const { t } = useTranslation()
  const percent = total > 0 ? Math.min(100, Math.round((done / total) * 100)) : 0
  return (
    <span className={`block ${className}`}>
      <span
        role="progressbar"
        aria-valuenow={percent}
        aria-valuemin={0}
        aria-valuemax={100}
        className="block h-1.5 overflow-hidden rounded-full bg-neutral-100"
      >
        {/* Brand cobalt; lh-t-progress swaps in an organization's own accent. */}
        <span className="lh-t-progress block h-full rounded-full bg-[var(--stti-cobalt)]" style={{ width: `${percent}%` }} />
      </span>
      <span className="mt-1.5 block text-xs text-neutral-500 tabular-nums">
        {t('courses.completed_of', { completed: done, total })}
      </span>
    </span>
  )
}
