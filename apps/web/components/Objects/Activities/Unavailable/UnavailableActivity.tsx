'use client'
import React from 'react'
import { useTranslation } from 'react-i18next'

/** Shown for a lesson whose type this app cannot run, for example one that came in with an imported course. */
export default function UnavailableActivity() {
  const { t } = useTranslation()
  return (
    <div role="status" className="rounded-2xl border border-neutral-200 bg-white p-8 text-center text-sm text-neutral-500">
      {t('activities.unavailable_type', 'This kind of lesson is not available.')}
    </div>
  )
}
