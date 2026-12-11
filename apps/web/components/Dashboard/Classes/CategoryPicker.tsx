'use client'
import React from 'react'
import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import Link from 'next/link'
import { SectionCard } from '@components/Dashboard/Shared/DashKit/DashKit'
import { categoriesOf, listCategories, setCategoriesOf } from '@services/classes/classes'
import { useClassApi } from './useClassApi'

/** The categories of one course or path. Each click saves. */
export default function CategoryPicker({ resourceUuid }: { resourceUuid: string }) {
  const { t } = useTranslation()
  const { orgId, token, busy, change, ready } = useClassApi()
  const { data: all } = useQuery({
    queryKey: ['classes-area', 'categories-offered', orgId],
    queryFn: () => listCategories(orgId, token),
    enabled: ready,
  })
  const { data: chosen } = useQuery({
    queryKey: ['classes-area', 'categories-of', resourceUuid],
    queryFn: () => categoriesOf(resourceUuid, token),
    enabled: ready && !!resourceUuid,
  })
  const chosenIds = new Set((chosen ?? []).map((c) => c.id))

  const toggle = (id: number) => {
    const next = new Set(chosenIds)
    if (!next.delete(id)) next.add(id)
    change(() => setCategoriesOf(resourceUuid, [...next], token))
  }

  return (
    <SectionCard title={t('classes_area.categories.title')} description={t('classes_area.categories.picker_hint')}>
      <div className="flex flex-wrap gap-2">
        {all?.length === 0 && (
          <Link href="/dash/org/categories" className="text-sm font-medium text-neutral-600 underline">
            {t('classes_area.categories.create_first')}
          </Link>
        )}
        {all?.map((category) => (
          <button
            key={category.id}
            type="button"
            aria-pressed={chosenIds.has(category.id)}
            disabled={busy || !chosen}
            onClick={() => toggle(category.id)}
            className={`rounded-full border px-3 py-1.5 text-sm font-medium transition-colors ${
              chosenIds.has(category.id)
                ? 'border-neutral-900 bg-neutral-900 text-white'
                : 'border-neutral-200 text-neutral-700 hover:bg-neutral-50'
            }`}
          >
            {category.name}
          </button>
        ))}
      </div>
    </SectionCard>
  )
}
