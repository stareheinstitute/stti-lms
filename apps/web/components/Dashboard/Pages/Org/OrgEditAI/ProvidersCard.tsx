'use client'

import React from 'react'
import toast from 'react-hot-toast'
import { useTranslation } from 'react-i18next'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Plug } from '@/lib/icons'
import { Button, Chip, INPUT, SectionCard } from '@components/Dashboard/Shared/DashKit/DashKit'
import { queryKeys } from '@/lib/query/keys'
import {
  createProvider,
  deleteProvider,
  errorDetail,
  fetchProviderModels,
  getModelSettings,
  updateProvider,
  type AiProvider,
} from '@services/ai/modelSettings'
import { PROVIDER_PRESETS, parseModelNames } from '@/lib/ai/providerPresets'

type Props = { orgId: number; accessToken: string; canEdit: boolean }

/**
 * Connects AI providers (Gemini, OpenAI, Anthropic, OpenRouter, or any
 * OpenAI-compatible service such as Inferway) and keeps their API keys. A key
 * is sent to the server once and never shown again, only its last four
 * characters. Which provider AI actually runs on is chosen in the model card.
 */
export default function ProvidersCard({ orgId, accessToken, canEdit }: Props) {
  const { t } = useTranslation()
  const queryClient = useQueryClient()
  const queryKey = queryKeys.aiModels.settings(orgId)
  const { data } = useQuery({
    queryKey,
    queryFn: async () => (await getModelSettings(orgId, accessToken)).data,
    enabled: !!orgId && !!accessToken && canEdit,
    staleTime: 60_000,
  })
  if (!canEdit || !data) return null

  const reload = () => queryClient.invalidateQueries({ queryKey })

  return (
    <SectionCard
      icon={<Plug size={18} className="text-violet-600" />}
      title={t('dashboard.organization.ai.providers.title', 'AI providers and API keys')}
      description={t(
        'dashboard.organization.ai.providers.description',
        'Connect the services your AI features can run on. Keys are stored encrypted and never shown again.'
      )}
    >
      <div className="flex flex-col gap-4" data-testid="ai-providers">
        {data.providers.length === 0 && (
          <p className="text-sm text-neutral-500">
            {t('dashboard.organization.ai.providers.none', 'No provider connected yet. AI uses the server’s own configuration.')}
          </p>
        )}
        <ul className="divide-y divide-neutral-100 rounded-xl ring-1 ring-neutral-200 empty:hidden">
          {data.providers.map((provider) => (
            <ProviderRow
              key={provider.id}
              provider={provider}
              isActive={data.provider_id === provider.id}
              orgId={orgId}
              accessToken={accessToken}
              onChanged={reload}
            />
          ))}
        </ul>
        <AddProviderForm orgId={orgId} accessToken={accessToken} onAdded={reload} />
      </div>
    </SectionCard>
  )
}

function ProviderRow(props: {
  provider: AiProvider
  isActive: boolean
  orgId: number
  accessToken: string
  onChanged: () => void
}) {
  const { t } = useTranslation()
  const { provider, orgId, accessToken } = props
  const [newKey, setNewKey] = React.useState('')
  const [confirmRemove, setConfirmRemove] = React.useState(false)
  const [busy, setBusy] = React.useState(false)

  const replaceKey = async () => {
    setBusy(true)
    const res = await updateProvider(orgId, provider.id, { api_key: newKey }, accessToken)
    setBusy(false)
    if (!res.success) return void toast.error(errorDetail(res, t('dashboard.organization.ai.providers.key_error', "The key couldn't be saved.")))
    setNewKey('')
    toast.success(t('dashboard.organization.ai.providers.key_saved', 'Key replaced.'))
    props.onChanged()
  }

  const fetchModels = async () => {
    setBusy(true)
    const listed = await fetchProviderModels(orgId, provider.id, accessToken)
    if (!listed.success || !listed.data) {
      setBusy(false)
      return void toast.error(errorDetail(listed, t('dashboard.organization.ai.providers.fetch_error', "The provider's models couldn't be read.")))
    }
    const res = await updateProvider(orgId, provider.id, { models: listed.data.models }, accessToken)
    setBusy(false)
    if (!res.success) return void toast.error(errorDetail(res, t('dashboard.organization.ai.providers.fetch_error', "The provider's models couldn't be read.")))
    toast.success(t('dashboard.organization.ai.providers.fetched', 'Key works. {{count}} models found.', { count: listed.data.models.length }))
    props.onChanged()
  }

  const remove = async () => {
    setBusy(true)
    const res = await deleteProvider(orgId, provider.id, accessToken)
    setBusy(false)
    if (!res.success) return void toast.error(t('dashboard.organization.ai.providers.remove_error', "The provider couldn't be removed."))
    props.onChanged()
  }

  return (
    <li className="flex flex-col gap-3 px-4 py-3">
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-sm font-medium text-neutral-900">{provider.label}</span>
        <Chip>{provider.kind}</Chip>
        {props.isActive && <Chip tone="emerald">{t('dashboard.organization.ai.providers.in_use', 'In use')}</Chip>}
        <Chip tone={provider.has_key ? 'sky' : 'amber'}>
          {provider.has_key
            ? t('dashboard.organization.ai.providers.key_hint', 'Key ending {{hint}}', { hint: provider.key_hint })
            : t('dashboard.organization.ai.providers.no_key', 'No key')}
        </Chip>
        <Chip>{t('dashboard.organization.ai.providers.model_count', '{{count}} models', { count: provider.models.length })}</Chip>
        {provider.base_url && <span className="truncate text-xs text-neutral-500">{provider.base_url}</span>}
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <input
          className={`${INPUT} max-w-xs`}
          type="password"
          autoComplete="off"
          value={newKey}
          onChange={(e) => setNewKey(e.target.value)}
          placeholder={t('dashboard.organization.ai.providers.new_key', 'Paste a new API key')}
          aria-label={t('dashboard.organization.ai.providers.new_key_for', 'New API key for {{name}}', { name: provider.label })}
        />
        <Button size="sm" onClick={replaceKey} disabled={busy || !newKey.trim()}>
          {t('dashboard.organization.ai.providers.replace_key', 'Replace key')}
        </Button>
        <Button size="sm" onClick={fetchModels} disabled={busy || !provider.has_key}>
          {t('dashboard.organization.ai.providers.check', 'Check key and load models')}
        </Button>
        {confirmRemove ? (
          <Button size="sm" variant="danger" onClick={remove} disabled={busy}>
            {t('dashboard.organization.ai.providers.confirm_remove', 'Confirm remove')}
          </Button>
        ) : (
          <Button size="sm" onClick={() => setConfirmRemove(true)} disabled={busy}>
            {t('dashboard.organization.ai.providers.remove', 'Remove')}
          </Button>
        )}
      </div>
    </li>
  )
}

function AddProviderForm(props: { orgId: number; accessToken: string; onAdded: () => void }) {
  const { t } = useTranslation()
  const [presetId, setPresetId] = React.useState(PROVIDER_PRESETS[0].id)
  const preset = PROVIDER_PRESETS.find((p) => p.id === presetId) ?? PROVIDER_PRESETS[0]
  const [label, setLabel] = React.useState(preset.label)
  const [baseUrl, setBaseUrl] = React.useState(preset.baseUrl)
  const [apiKey, setApiKey] = React.useState('')
  const [models, setModels] = React.useState('')
  const [busy, setBusy] = React.useState(false)
  const needsAddress = preset.kind === 'openai_compatible'

  const pick = (id: string) => {
    const next = PROVIDER_PRESETS.find((p) => p.id === id) ?? PROVIDER_PRESETS[0]
    setPresetId(next.id)
    setLabel(next.label)
    setBaseUrl(next.baseUrl)
  }

  const add = async () => {
    setBusy(true)
    const res = await createProvider(
      props.orgId,
      { label, kind: preset.kind, base_url: needsAddress ? baseUrl : null, api_key: apiKey, models: parseModelNames(models) },
      props.accessToken
    )
    setBusy(false)
    if (!res.success) return void toast.error(errorDetail(res, t('dashboard.organization.ai.providers.add_error', "The provider couldn't be added.")))
    setApiKey('')
    setModels('')
    toast.success(t('dashboard.organization.ai.providers.added', 'Provider connected.'))
    props.onAdded()
  }

  return (
    <div className="grid gap-3 rounded-xl bg-neutral-50 p-4 sm:grid-cols-2">
      <label className="flex flex-col gap-1 text-xs font-medium text-neutral-600">
        {t('dashboard.organization.ai.providers.service', 'Service')}
        <select className={INPUT} value={presetId} onChange={(e) => pick(e.target.value)}>
          {PROVIDER_PRESETS.map((p) => (
            <option key={p.id} value={p.id}>{p.label}</option>
          ))}
        </select>
      </label>
      <label className="flex flex-col gap-1 text-xs font-medium text-neutral-600">
        {t('dashboard.organization.ai.providers.name', 'Name')}
        <input className={INPUT} value={label} onChange={(e) => setLabel(e.target.value)} />
      </label>
      {needsAddress && (
        <label className="flex flex-col gap-1 text-xs font-medium text-neutral-600 sm:col-span-2">
          {t('dashboard.organization.ai.providers.address', 'API address (base URL)')}
          <input className={INPUT} value={baseUrl} onChange={(e) => setBaseUrl(e.target.value)} placeholder="https://api.example.com/v1" />
        </label>
      )}
      <label className="flex flex-col gap-1 text-xs font-medium text-neutral-600 sm:col-span-2">
        {t('dashboard.organization.ai.providers.key', 'API key')}
        <input className={INPUT} type="password" autoComplete="off" value={apiKey} onChange={(e) => setApiKey(e.target.value)} />
      </label>
      <label className="flex flex-col gap-1 text-xs font-medium text-neutral-600 sm:col-span-2">
        {t('dashboard.organization.ai.providers.models', 'Models (optional: one per line, or load them after adding)')}
        <textarea className={INPUT} rows={2} value={models} onChange={(e) => setModels(e.target.value)} />
      </label>
      <div className="sm:col-span-2">
        <Button variant="primary" onClick={add} disabled={busy || !label.trim() || !apiKey.trim() || (needsAddress && !baseUrl.trim())}>
          {t('dashboard.organization.ai.providers.add', 'Connect provider')}
        </Button>
      </div>
    </div>
  )
}
