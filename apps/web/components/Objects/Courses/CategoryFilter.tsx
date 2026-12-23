'use client'
import React, { useEffect, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { useLHSession } from '@components/Contexts/LHSessionContext'
import { courseUuidsInCategories, listCategories } from '@services/classes/classes'

/**
 * Chips that narrow the catalogue to courses in any of the chosen categories.
 * Reports the matching course uuids, or null when nothing is chosen. Renders
 * nothing when the institute has no categories.
 */
export default function CategoryFilter({ orgId, orgslug, onChange }: {
  orgId?: number
  orgslug: string
  onChange: (_courseUuids: Set<string> | null) => void
}) {
  const { t } = useTranslation()
  const session = useLHSession() as any
  const token = session?.data?.tokens?.access_token as string | undefined
  const [selected, setSelected] = useState<number[]>([])
  const { data: categories } = useQuery({
    queryKey: ['classes-area', 'categories-offered', orgId],
    queryFn: () => listCategories(orgId as number, token),
    enabled: !!orgId,
    staleTime: 60_000,
  })
  const { data: matching } = useQuery({
    queryKey: ['classes-area', 'courses-in', orgslug, selected, !!token],
    queryFn: () => courseUuidsInCategories(orgslug, selected, token),
    enabled: selected.length > 0,
  })

  useEffect(() => {
    onChange(selected.length > 0 && matching ? matching : null)
  }, [selected, matching, onChange])

  if (!categories?.length) return null

  const chip = (active: boolean) =>
    `rounded-full border px-3 py-1.5 text-sm font-medium transition-colors ${
      active ? 'border-neutral-900 bg-neutral-900 text-white' : 'border-neutral-200 bg-white text-neutral-700 hover:bg-neutral-50'
    }`

  return (
    <div className="flex flex-wrap gap-2" role="group" aria-label={t('classes_area.categories.title')}>
      <button type="button" aria-pressed={selected.length === 0} onClick={() => setSelected([])} className={chip(selected.length === 0)}>
        {t('classes_area.categories.all')}
      </button>
      {categories.map((category) => {
        const active = selected.includes(category.id)
        return (
          <button
            key={category.id}
            type="button"
            aria-pressed={active}
            onClick={() => setSelected(active ? selected.filter((id) => id !== category.id) : [...selected, category.id])}
            className={chip(active)}
          >
            {category.name}
          </button>
        )
      })}
    </div>
  )
}
