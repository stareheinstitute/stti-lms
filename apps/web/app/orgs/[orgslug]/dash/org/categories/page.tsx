'use client'
import React, { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { ArrowDown, ArrowUp, SquaresFour } from '@/lib/icons'
import {
  BTN_PRIMARY,
  BTN_SECONDARY_SM,
  Chip,
  DashPageHeader,
  EmptyState,
  INPUT,
} from '@components/Dashboard/Shared/DashKit/DashKit'
import { useClassApi } from '@components/Dashboard/Classes/useClassApi'
import {
  Category,
  changeCategory,
  createCategory,
  listCategories,
  removeCategory,
  reorderCategories,
} from '@services/classes/classes'

const STARTER_KEYS = ['mathematics', 'accounting', 'technology', 'ai', 'sciences', 'languages', 'business'] as const

export default function CategoriesPage() {
  const { t } = useTranslation()
  const { orgId, token, busy, change, ready } = useClassApi()
  const [name, setName] = useState('')
  const { data: categories, isLoading } = useQuery({
    queryKey: ['classes-area', 'categories', orgId],
    queryFn: () => listCategories(orgId, token, true),
    enabled: ready,
  })

  const add = async (event: React.FormEvent) => {
    event.preventDefault()
    if (!name.trim()) return
    if (await change(() => createCategory(orgId, name, token))) setName('')
  }

  const addStarters = () =>
    change(async () => {
      for (const key of STARTER_KEYS) await createCategory(orgId, t(`classes_area.categories.starters.${key}`), token)
    })

  const move = (index: number, step: -1 | 1) => {
    const ids = (categories ?? []).map((c) => c.id)
    ;[ids[index], ids[index + step]] = [ids[index + step], ids[index]]
    change(() => reorderCategories(orgId, ids, token))
  }

  return (
    <div className="flex w-full min-w-0 flex-col gap-5 px-4 pb-10 sm:px-10">
      <DashPageHeader
        breadcrumbs={[{ label: t('classes_area.categories.title'), href: '/dash/org/categories' }]}
        title={t('classes_area.categories.title')}
        subtitle={t('classes_area.categories.subtitle')}
      />

      <form onSubmit={add} className="flex max-w-xl gap-2">
        <input
          className={INPUT}
          value={name}
          onChange={(e) => setName(e.target.value)}
          maxLength={80}
          placeholder={t('classes_area.categories.new_placeholder')}
          aria-label={t('classes_area.categories.new_placeholder')}
        />
        <button type="submit" disabled={busy || !name.trim()} className={`${BTN_PRIMARY} shrink-0`}>
          {t('classes_area.add')}
        </button>
      </form>

      {!isLoading && categories?.length === 0 && (
        <EmptyState
          icon={<SquaresFour size={22} />}
          title={t('classes_area.categories.empty')}
          description={STARTER_KEYS.map((key) => t(`classes_area.categories.starters.${key}`)).join(', ')}
          action={
            <button type="button" disabled={busy} onClick={addStarters} className={BTN_SECONDARY_SM}>
              {t('classes_area.categories.add_starters')}
            </button>
          }
        />
      )}

      {!!categories?.length && (
        <ul className="max-w-3xl divide-y divide-neutral-100 rounded-2xl bg-white nice-shadow">
          {categories.map((category, index) => (
            <CategoryRow
              key={category.id}
              category={category}
              busy={busy}
              onUp={index > 0 ? () => move(index, -1) : undefined}
              onDown={index < categories.length - 1 ? () => move(index, 1) : undefined}
              onRename={(next) => change(() => changeCategory(category.id, { name: next }, token))}
              onRestore={() => change(() => changeCategory(category.id, { archived: false }, token))}
              onRemove={() => change(() => removeCategory(category.id, token))}
            />
          ))}
        </ul>
      )}
    </div>
  )
}

function CategoryRow({ category, busy, onUp, onDown, onRename, onRestore, onRemove }: {
  category: Category
  busy: boolean
  onUp?: () => void
  onDown?: () => void
  onRename: (_name: string) => void
  onRestore: () => void
  onRemove: () => void
}) {
  const { t } = useTranslation()
  const [draft, setDraft] = useState<string | null>(null)

  const save = (event: React.FormEvent) => {
    event.preventDefault()
    if (draft?.trim() && draft !== category.name) onRename(draft)
    setDraft(null)
  }

  return (
    <li className="flex flex-wrap items-center gap-2 px-4 py-3">
      <div className="flex gap-1">
        <button type="button" disabled={busy || !onUp} onClick={onUp} aria-label={t('classes_area.move_up')} className="rounded p-1 hover:bg-neutral-100 disabled:opacity-30">
          <ArrowUp size={14} />
        </button>
        <button type="button" disabled={busy || !onDown} onClick={onDown} aria-label={t('classes_area.move_down')} className="rounded p-1 hover:bg-neutral-100 disabled:opacity-30">
          <ArrowDown size={14} />
        </button>
      </div>
      {draft === null ? (
        <span className="min-w-0 flex-1 truncate text-sm font-medium text-neutral-900">{category.name}</span>
      ) : (
        <form onSubmit={save} className="flex min-w-0 flex-1 gap-2">
          <input autoFocus className={INPUT} value={draft} maxLength={80} onChange={(e) => setDraft(e.target.value)} />
          <button type="submit" className={BTN_SECONDARY_SM}>{t('classes_area.save')}</button>
        </form>
      )}
      {category.archived && <Chip>{t('classes_area.status.archived')}</Chip>}
      {draft === null && (
        <button type="button" onClick={() => setDraft(category.name)} className={BTN_SECONDARY_SM}>
          {t('classes_area.rename')}
        </button>
      )}
      <button type="button" disabled={busy} onClick={category.archived ? onRestore : onRemove} className={BTN_SECONDARY_SM}>
        {category.archived ? t('classes_area.restore') : t('classes_area.remove')}
      </button>
    </li>
  )
}
