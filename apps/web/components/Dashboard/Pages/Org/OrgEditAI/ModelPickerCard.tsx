'use client'

import React from 'react'
import toast from 'react-hot-toast'
import { useTranslation } from 'react-i18next'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowsClockwise, Robot } from '@/lib/icons'
import { Button, Chip, INPUT, SectionCard } from '@components/Dashboard/Shared/DashKit/DashKit'
import { queryKeys } from '@/lib/query/keys'
import { getModelSettings, saveModelSettings, type FreeModel } from '@services/ai/modelSettings'
import { parseLimit, toggleFallback } from '@/lib/ai/modelChoices'

type Props = { orgId: number; accessToken: string; canEdit: boolean }

/**
 * Chooses which free OpenRouter model answers every AI feature (grading
 * included), the models tried when it fails, and how many free calls are
 * allowed a day. The list is OpenRouter's live free catalogue, so models that
 * get retired disappear and new ones appear without a release.
 */
export default function ModelPickerCard({ orgId, accessToken, canEdit }: Props) {
  const { t } = useTranslation()
  const queryClient = useQueryClient()
  const [search, setSearch] = React.useState('')
  const [primary, setPrimary] = React.useState<string | null>(null)
  const [fallbacks, setFallbacks] = React.useState<string[]>([])
  const [dailyLimit, setDailyLimit] = React.useState('')
  const [userLimit, setUserLimit] = React.useState('')
  const [busy, setBusy] = React.useState(false)

  const { data, refetch, isFetching } = useQuery({
    queryKey: queryKeys.aiModels.settings(orgId),
    queryFn: async () => (await getModelSettings(orgId, accessToken)).data,
    enabled: !!orgId && !!accessToken && canEdit,
    staleTime: 60_000,
  })

  React.useEffect(() => {
    if (!data) return
    setPrimary(data.primary_model)
    setFallbacks(data.fallback_models)
    setDailyLimit(data.daily_call_limit ? String(data.daily_call_limit) : '')
    setUserLimit(data.per_user_daily_limit ? String(data.per_user_daily_limit) : '')
  }, [data])

  if (!canEdit || !data) return null

  const shown = data.models.filter((m) => `${m.id} ${m.name}`.toLowerCase().includes(search.trim().toLowerCase()))

  const refreshList = async () => {
    const fresh = await getModelSettings(orgId, accessToken, true)
    if (fresh.data) queryClient.setQueryData(queryKeys.aiModels.settings(orgId), fresh.data)
    else refetch()
  }

  const save = async () => {
    setBusy(true)
    const res = await saveModelSettings(
      orgId,
      {
        primary_model: primary,
        fallback_models: fallbacks,
        daily_call_limit: parseLimit(dailyLimit),
        per_user_daily_limit: parseLimit(userLimit),
      },
      accessToken
    )
    setBusy(false)
    if (!res.success || !res.data) {
      toast.error(t('dashboard.organization.ai.models.save_error', "The model choice couldn't be saved."))
      return
    }
    queryClient.setQueryData(queryKeys.aiModels.settings(orgId), res.data)
    toast.success(t('dashboard.organization.ai.models.saved', 'AI model choice saved.'))
  }

  return (
    <SectionCard
      icon={<Robot size={18} className="text-violet-600" />}
      title={t('dashboard.organization.ai.models.title', 'Free AI models (OpenRouter)')}
      description={t(
        'dashboard.organization.ai.models.description',
        'Pick the model that answers AI features and grading. If it fails, the fallbacks are tried in order.'
      )}
      actions={
        <Button size="sm" onClick={refreshList} disabled={isFetching}>
          <ArrowsClockwise size={14} />
          {t('dashboard.organization.ai.models.refresh', 'Refresh list')}
        </Button>
      }
    >
      <div className="flex flex-col gap-4" data-testid="ai-model-picker">
        <input
          className={INPUT}
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder={t('dashboard.organization.ai.models.search', 'Search {{count}} free models', { count: data.models.length })}
          aria-label={t('dashboard.organization.ai.models.search_label', 'Search models')}
        />
        <ul className="max-h-80 divide-y divide-neutral-100 overflow-y-auto rounded-xl ring-1 ring-neutral-200">
          {shown.map((model) => (
            <ModelRow
              key={model.id}
              model={model}
              isPrimary={primary === model.id}
              fallbackPosition={fallbacks.indexOf(model.id) + 1}
              onPick={() => setPrimary(primary === model.id ? null : model.id)}
              onToggleFallback={() => setFallbacks(toggleFallback(fallbacks, model.id))}
            />
          ))}
        </ul>
        <div className="grid gap-3 sm:grid-cols-2">
          <LimitField
            label={t('dashboard.organization.ai.models.daily_limit', 'Free calls a day (everyone)')}
            hint={t('dashboard.organization.ai.models.default_is', 'Default {{count}}', { count: data.default_daily_call_limit })}
            value={dailyLimit}
            onChange={setDailyLimit}
          />
          <LimitField
            label={t('dashboard.organization.ai.models.user_limit', 'Free calls a day (per person)')}
            hint={t('dashboard.organization.ai.models.default_is', 'Default {{count}}', { count: data.default_per_user_daily_limit })}
            value={userLimit}
            onChange={setUserLimit}
          />
        </div>
        <div>
          <Button variant="primary" onClick={save} disabled={busy}>
            {t('dashboard.organization.ai.models.save', 'Save model choice')}
          </Button>
        </div>
      </div>
    </SectionCard>
  )
}

function ModelRow(props: {
  model: FreeModel
  isPrimary: boolean
  fallbackPosition: number
  onPick: () => void
  onToggleFallback: () => void
}) {
  const { t } = useTranslation()
  const { model, isPrimary, fallbackPosition } = props
  return (
    <li className="flex flex-wrap items-center gap-3 px-3 py-2.5">
      <input
        type="radio"
        name="primary-model"
        checked={isPrimary}
        onChange={props.onPick}
        onClick={isPrimary ? props.onPick : undefined}
        aria-label={t('dashboard.organization.ai.models.use_model', 'Use {{name}}', { name: model.name })}
      />
      <div className="min-w-0 flex-1">
        <div className="truncate text-sm font-medium text-neutral-900">{model.name}</div>
        <div className="truncate text-xs text-neutral-500">{model.id}</div>
      </div>
      {model.suits_grading && <Chip tone="emerald">{t('dashboard.organization.ai.models.suits_grading', 'Good for grading')}</Chip>}
      {model.accepts_images && <Chip tone="sky">{t('dashboard.organization.ai.models.images', 'Images')}</Chip>}
      <Chip>{`${Math.round(model.context_length / 1000)}K`}</Chip>
      <label className="flex items-center gap-1.5 text-xs text-neutral-600">
        <input type="checkbox" checked={fallbackPosition > 0} disabled={isPrimary} onChange={props.onToggleFallback} />
        {fallbackPosition > 0
          ? t('dashboard.organization.ai.models.fallback_n', 'Fallback {{n}}', { n: fallbackPosition })
          : t('dashboard.organization.ai.models.fallback', 'Fallback')}
      </label>
    </li>
  )
}

function LimitField(props: { label: string; hint: string; value: string; onChange: (v: string) => void }) {
  return (
    <label className="flex flex-col gap-1 text-xs font-medium text-neutral-600">
      {props.label}
      <input
        className={INPUT}
        inputMode="numeric"
        value={props.value}
        onChange={(e) => props.onChange(e.target.value.replace(/\D/g, ''))}
        placeholder={props.hint}
      />
    </label>
  )
}
