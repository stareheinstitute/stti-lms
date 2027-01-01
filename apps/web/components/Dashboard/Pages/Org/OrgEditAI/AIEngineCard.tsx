'use client'

import React from 'react'
import toast from 'react-hot-toast'
import { useTranslation } from 'react-i18next'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { CaretDown, CaretUp, Check, Key, Plus, Robot, Warning, X } from '@/lib/icons'
import { Button, Chip, INPUT, SectionCard } from '@components/Dashboard/Shared/DashKit/DashKit'
import { queryKeys } from '@/lib/query/keys'
import {
  createProvider,
  deleteProvider,
  errorDetail,
  fetchProviderModels,
  getModelSettings,
  saveModelSettings,
  testModel,
  type ModelTestResult,
  updateProvider,
  type AiProvider,
  type FreeModel,
} from '@services/ai/modelSettings'
import { PROVIDER_PRESETS } from '@/lib/ai/providerPresets'
import { MAX_FALLBACKS, addFallback, isFreeModel, parseLimit } from '@/lib/ai/modelChoices'

type Props = { orgId: number; accessToken: string; canEdit: boolean }
type ModelOption = { id: string; name: string; free?: FreeModel }

const SERVER_DEFAULT = 'server'
const toKey = (id: number | null) => (id == null ? SERVER_DEFAULT : String(id))
const fromKey = (key: string) => (key === SERVER_DEFAULT ? null : Number(key))

/**
 * One place to decide what AI runs on: which provider (and its key), which
 * model, and what to try if that model fails. Reads top to bottom as the
 * decision is made: provider, then model, then backups, then Save.
 * Keys are sent once and never shown again, only their last four characters.
 */
export default function AIEngineCard({ orgId, accessToken, canEdit }: Props) {
  const { t } = useTranslation()
  const queryClient = useQueryClient()
  const queryKey = queryKeys.aiModels.settings(orgId)
  const { data, refetch, isFetching } = useQuery({
    queryKey,
    queryFn: async () => (await getModelSettings(orgId, accessToken)).data,
    enabled: !!orgId && !!accessToken && canEdit,
    staleTime: 60_000,
  })

  const [providerId, setProviderId] = React.useState<number | null>(null)
  const [primary, setPrimary] = React.useState<string | null>(null)
  const [fallbacks, setFallbacks] = React.useState<string[]>([])
  const [dailyLimit, setDailyLimit] = React.useState('')
  const [userLimit, setUserLimit] = React.useState('')
  const [typedModel, setTypedModel] = React.useState('')
  const [showTyped, setShowTyped] = React.useState(false)
  const [adding, setAdding] = React.useState(false)
  const [saving, setSaving] = React.useState(false)
  const [tests, setTests] = React.useState<Record<string, ModelTestResult | 'running'>>({})

  const load = React.useCallback((saved: NonNullable<typeof data>) => {
    setProviderId(saved.provider_id)
    setPrimary(saved.primary_model)
    setFallbacks(saved.fallback_models)
    setDailyLimit(saved.daily_call_limit ? String(saved.daily_call_limit) : '')
    setUserLimit(saved.per_user_daily_limit ? String(saved.per_user_daily_limit) : '')
  }, [])
  React.useEffect(() => {
    if (data) load(data)
  }, [data, load])

  if (!canEdit || !data) return null

  const provider = data.providers.find((p) => p.id === providerId) ?? null
  const options: ModelOption[] = provider
    ? [...new Set([...provider.models, ...[primary, ...fallbacks].filter((n): n is string => !!n)])].map((id) => ({ id, name: id }))
    : data.models.map((m) => ({ id: m.id, name: m.name, free: m }))
  const canPickModel = !!provider || data.models.length > 0
  const backupChoices = options.filter((o) => o.id !== primary && !fallbacks.includes(o.id))
  const usesFreeModels = options.some((o) => isFreeModel(o.id)) || [primary, ...fallbacks].some((n) => !!n && isFreeModel(n))

  const dirty =
    providerId !== data.provider_id ||
    primary !== data.primary_model ||
    JSON.stringify(fallbacks) !== JSON.stringify(data.fallback_models) ||
    parseLimit(dailyLimit) !== (data.daily_call_limit || null) ||
    parseLimit(userLimit) !== (data.per_user_daily_limit || null)

  const savedProvider = data.providers.find((p) => p.id === data.provider_id) ?? null
  const reload = () => queryClient.invalidateQueries({ queryKey })

  const chooseProvider = (id: number | null) => {
    if (id === providerId) return
    setTests({})
    setProviderId(id)
    setPrimary(null)
    setFallbacks([])
    setShowTyped(false)
  }

  const addTyped = () => {
    const name = typedModel.trim()
    if (!name) return
    if (!primary) setPrimary(name)
    else setFallbacks(addFallback(fallbacks, primary, name))
    setTypedModel('')
  }

  // What gets tried: the main model (or the server's default when no provider is chosen), then each backup.
  const toTest: (string | null)[] = provider ? [primary, ...fallbacks].filter((n) => !!n) : primary ? [primary, ...fallbacks] : [null]
  const nothingToTest = !!provider && !primary

  const runTests = async () => {
    setTests({})
    for (const name of toTest) {
      const key = name ?? ''
      setTests((current) => ({ ...current, [key]: 'running' }))
      const res = await testModel(orgId, { provider_id: providerId, model: name }, accessToken)
      const outcome: ModelTestResult = res.data && 'ok' in res.data
        ? res.data
        : { ok: false, model: key, error: errorDetail(res, t('dashboard.organization.ai.engine.test_unreachable', 'The test could not be run.')) }
      setTests((current) => ({ ...current, [key]: outcome }))
    }
  }
  const testing = Object.values(tests).includes('running')

  const save = async () => {
    setSaving(true)
    const res = await saveModelSettings(
      orgId,
      {
        provider_id: providerId,
        primary_model: primary,
        fallback_models: fallbacks,
        daily_call_limit: parseLimit(dailyLimit),
        per_user_daily_limit: parseLimit(userLimit),
      },
      accessToken
    )
    setSaving(false)
    if (!res.success || !res.data) {
      toast.error(errorDetail(res, t('dashboard.organization.ai.models.save_error', "The model choice couldn't be saved.")))
      return
    }
    queryClient.setQueryData(queryKey, res.data)
    toast.success(t('dashboard.organization.ai.models.saved', 'AI model choice saved.'))
  }

  const refreshFreeList = async () => {
    const fresh = await getModelSettings(orgId, accessToken, true)
    if (fresh.data) queryClient.setQueryData(queryKey, fresh.data)
    else refetch()
  }

  return (
    <SectionCard
      icon={<Robot size={18} className="text-violet-600" />}
      title={t('dashboard.organization.ai.engine.title', 'AI provider and model')}
      description={
        savedProvider
          ? t('dashboard.organization.ai.engine.running_on', 'Running on {{provider}}{{model}}', {
              provider: savedProvider.label,
              model: data.primary_model ? ` · ${data.primary_model}` : '',
            })
          : t('dashboard.organization.ai.engine.running_default', 'Running on the key your host configured.')
      }
      bodyClassName="px-5 pb-5 pt-4"
    >
      <div className="flex flex-col gap-6" data-testid="ai-engine">
        <Step number={1} title={t('dashboard.organization.ai.engine.step_provider', 'Provider')}>
          <ul className="divide-y divide-neutral-100 rounded-xl ring-1 ring-neutral-200" role="radiogroup">
            <ProviderChoice
              checked={providerId === null}
              onSelect={() => chooseProvider(null)}
              title={t('dashboard.organization.ai.engine.server_default', 'Server default')}
              hint={t('dashboard.organization.ai.engine.server_default_hint', 'Uses the key your host set up.')}
            />
            {data.providers.map((p) => (
              <ProviderChoice
                key={p.id}
                checked={providerId === p.id}
                onSelect={() => chooseProvider(p.id)}
                title={p.label}
                hint={
                  p.has_key
                    ? t('dashboard.organization.ai.engine.provider_hint', 'Key ending {{hint}} · {{count}} models', { hint: p.key_hint, count: p.models.length })
                    : t('dashboard.organization.ai.providers.no_key', 'No key')
                }
                manage={
                  <ManagePanel
                    provider={p}
                    orgId={orgId}
                    accessToken={accessToken}
                    onChanged={reload}
                    onRemoved={() => {
                      if (providerId === p.id) chooseProvider(null)
                      reload()
                    }}
                  />
                }
              />
            ))}
          </ul>
          {adding ? (
            <AddProviderForm
              orgId={orgId}
              accessToken={accessToken}
              onCancel={() => setAdding(false)}
              onAdded={async (id) => {
                setAdding(false)
                await reload()
                chooseProvider(id)
              }}
            />
          ) : (
            <div>
              <Button size="sm" onClick={() => setAdding(true)}>
                <Plus size={14} />
                {t('dashboard.organization.ai.engine.add_provider', 'Add a provider')}
              </Button>
            </div>
          )}
        </Step>

        <Step number={2} title={t('dashboard.organization.ai.engine.step_model', 'Model')}>
          {!canPickModel ? (
            <p className="text-sm text-neutral-500">
              {t('dashboard.organization.ai.engine.model_follows_host', 'The model follows your host’s setup. Add a provider above to choose one here.')}
            </p>
          ) : (
            <>
              <label className="flex flex-col gap-1 text-xs font-medium text-neutral-600">
                {t('dashboard.organization.ai.engine.main_model', 'Main model')}
                <div className="flex gap-2">
                  <select
                    className={INPUT}
                    value={primary ?? ''}
                    onChange={(e) => {
                      const next = e.target.value || null
                      setPrimary(next)
                      setFallbacks(fallbacks.filter((f) => f !== next))
                    }}
                  >
                    <option value="">{t('dashboard.organization.ai.engine.default_model', 'Default for each feature')}</option>
                    <ModelOptions options={options} />
                  </select>
                  {!provider && (
                    <Button size="sm" onClick={refreshFreeList} disabled={isFetching}>
                      {t('dashboard.organization.ai.models.refresh', 'Refresh list')}
                    </Button>
                  )}
                </div>
              </label>

              <div className="flex flex-col gap-2">
                <span className="text-xs font-medium text-neutral-600">
                  {t('dashboard.organization.ai.engine.backups', 'If it fails, try these next')}
                </span>
                <div className="flex flex-wrap items-center gap-2">
                  {fallbacks.map((name, index) => (
                    <span key={name} className="inline-flex items-center gap-1 rounded-full bg-neutral-100 py-1 pe-1 ps-3 text-xs font-medium text-neutral-700">
                      <span className="tabular-nums text-neutral-400">{index + 1}</span>
                      {name}
                      <button
                        type="button"
                        onClick={() => setFallbacks(fallbacks.filter((f) => f !== name))}
                        aria-label={t('dashboard.organization.ai.engine.remove_backup', 'Remove {{name}}', { name })}
                        className="flex h-5 w-5 items-center justify-center rounded-full text-neutral-500 hover:bg-neutral-200 hover:text-neutral-800"
                      >
                        <X size={10} />
                      </button>
                    </span>
                  ))}
                  {fallbacks.length < MAX_FALLBACKS && backupChoices.length > 0 && (
                    <select
                      className={`${INPUT} !w-auto max-w-[16rem]`}
                      value=""
                      onChange={(e) => setFallbacks(addFallback(fallbacks, primary, e.target.value))}
                      aria-label={t('dashboard.organization.ai.engine.add_backup', 'Add a backup model')}
                    >
                      <option value="">{t('dashboard.organization.ai.engine.add_backup_option', '+ Add a backup')}</option>
                      <ModelOptions options={backupChoices} />
                    </select>
                  )}
                  {fallbacks.length === 0 && backupChoices.length === 0 && (
                    <span className="text-xs text-neutral-400">{t('dashboard.organization.ai.engine.no_backups', 'None')}</span>
                  )}
                </div>
              </div>

              {provider && (
                showTyped || provider.models.length === 0 ? (
                  <div className="flex gap-2">
                    <input
                      className={INPUT}
                      value={typedModel}
                      onChange={(e) => setTypedModel(e.target.value)}
                      onKeyDown={(e) => e.key === 'Enter' && addTyped()}
                      placeholder={t('dashboard.organization.ai.models.type_model', 'Type a model name, e.g. gpt-4o-mini')}
                      aria-label={t('dashboard.organization.ai.models.type_model_label', 'Model name')}
                    />
                    <Button size="sm" onClick={addTyped} disabled={!typedModel.trim()}>
                      {primary
                        ? t('dashboard.organization.ai.engine.add_as_backup', 'Add as backup')
                        : t('dashboard.organization.ai.engine.use_as_main', 'Use as main')}
                    </Button>
                  </div>
                ) : (
                  <button type="button" onClick={() => setShowTyped(true)} className="self-start text-xs font-medium text-neutral-500 underline-offset-2 hover:text-neutral-800 hover:underline">
                    {t('dashboard.organization.ai.engine.model_not_listed', 'A model that isn’t listed?')}
                  </button>
                )
              )}
            </>
          )}
        </Step>

        <Step number={3} title={t('dashboard.organization.ai.engine.step_try', 'Try it')}>
          <p className="text-sm text-neutral-500">
            {t('dashboard.organization.ai.engine.try_hint', 'Sends one short question with the choices above, before you save. Nothing is changed.')}
          </p>
          <div>
            <Button size="sm" onClick={runTests} disabled={testing || nothingToTest}>
              {testing ? t('dashboard.organization.ai.engine.testing', 'Testing…') : t('dashboard.organization.ai.engine.test', 'Test this setup')}
            </Button>
            {nothingToTest && (
              <span className="ms-3 text-xs text-neutral-500">{t('dashboard.organization.ai.engine.choose_first', 'Choose a main model first.')}</span>
            )}
          </div>
          {Object.keys(tests).length > 0 && (
            <ul className="divide-y divide-neutral-100 rounded-xl ring-1 ring-neutral-200" aria-live="polite">
              {toTest.map((name) => (
                <TestRow key={name ?? 'default'} name={name} result={tests[name ?? '']} />
              ))}
            </ul>
          )}
        </Step>

        {usesFreeModels && (
          <details className="group rounded-xl ring-1 ring-neutral-200">
            <summary className="flex cursor-pointer list-none items-center justify-between px-4 py-3 text-sm font-medium text-neutral-800">
              {t('dashboard.organization.ai.engine.limits', 'Daily limits for free models')}
              <CaretDown size={14} className="text-neutral-400 transition-transform group-open:rotate-180" />
            </summary>
            <div className="grid gap-3 px-4 pb-4 sm:grid-cols-2">
              <LimitField
                label={t('dashboard.organization.ai.models.daily_limit', 'Free-model calls a day (everyone)')}
                hint={t('dashboard.organization.ai.models.default_is', 'Default {{count}}', { count: data.default_daily_call_limit })}
                value={dailyLimit}
                onChange={setDailyLimit}
              />
              <LimitField
                label={t('dashboard.organization.ai.models.user_limit', 'Free-model calls a day (per person)')}
                hint={t('dashboard.organization.ai.models.default_is', 'Default {{count}}', { count: data.default_per_user_daily_limit })}
                value={userLimit}
                onChange={setUserLimit}
              />
            </div>
          </details>
        )}

        <div className={`flex flex-wrap items-center gap-3 border-t border-neutral-100 pt-4 transition-opacity ${dirty ? 'opacity-100' : 'opacity-60'}`}>
          <Button variant="primary" onClick={save} disabled={!dirty || saving}>
            {t('dashboard.organization.ai.models.save', 'Save model choice')}
          </Button>
          {dirty && (
            <>
              <Button onClick={() => load(data)} disabled={saving}>
                {t('dashboard.organization.ai.engine.discard', 'Discard changes')}
              </Button>
              <span className="text-xs text-neutral-500" role="status">
                {t('dashboard.organization.ai.engine.unsaved', 'You have unsaved changes.')}
              </span>
            </>
          )}
        </div>
      </div>
    </SectionCard>
  )
}

function TestRow({ name, result }: { name: string | null; result: ModelTestResult | 'running' | undefined }) {
  const { t } = useTranslation()
  const label = name ?? t('dashboard.organization.ai.engine.default_model_row', 'Server default model')
  return (
    <li className="flex items-start gap-3 px-4 py-2.5 text-sm">
      <span className="mt-0.5 shrink-0">
        {result === 'running' || result === undefined ? (
          <span className="block h-3.5 w-3.5 animate-spin rounded-full border-2 border-neutral-300 border-t-neutral-600" />
        ) : result.ok ? (
          <Check size={14} className="text-emerald-600" />
        ) : (
          <Warning size={14} className="text-rose-600" />
        )}
      </span>
      <div className="min-w-0 flex-1">
        <div className="truncate font-medium text-neutral-900">{label}</div>
        {result && result !== 'running' && (
          <div className={`text-xs ${result.ok ? 'text-neutral-500' : 'text-rose-700'} break-words`}>
            {result.ok
              ? t('dashboard.organization.ai.engine.test_ok', 'Answered “{{reply}}” in {{ms}} ms', { reply: result.reply, ms: result.milliseconds })
              : result.error}
          </div>
        )}
        {result && result !== 'running' && result.request && (
          <details className="mt-1.5">
            <summary className="cursor-pointer text-xs font-medium text-neutral-500 hover:text-neutral-800">
              {t('dashboard.organization.ai.engine.test_details', 'Request and response')}
            </summary>
            <pre className="mt-1.5 max-h-72 overflow-auto rounded-lg bg-neutral-50 p-3 text-[11px] leading-relaxed text-neutral-700 ring-1 ring-neutral-200" tabIndex={0}>
              {JSON.stringify({ request: result.request, response: result.response }, null, 2)}
            </pre>
          </details>
        )}
      </div>
    </li>
  )
}

function Step(props: { number: number; title: string; children: React.ReactNode }) {
  return (
    <section className="flex flex-col gap-3" aria-label={props.title}>
      <h3 className="flex items-center gap-2 text-sm font-semibold text-neutral-900">
        <span className="flex h-5 w-5 items-center justify-center rounded-full bg-neutral-900 text-[11px] font-semibold text-white" aria-hidden>
          {props.number}
        </span>
        {props.title}
      </h3>
      {props.children}
    </section>
  )
}

/** Free models are grouped so the ones that suit grading come first; plain model names stay flat. */
function ModelOptions({ options }: { options: ModelOption[] }) {
  const { t } = useTranslation()
  const grading = options.filter((o) => o.free?.suits_grading)
  const rest = options.filter((o) => !o.free?.suits_grading)
  const render = (o: ModelOption) => (
    <option key={o.id} value={o.id}>
      {o.name === o.id ? o.id : `${o.name} (${o.id})`}
    </option>
  )
  if (grading.length === 0) return <>{rest.map(render)}</>
  return (
    <>
      <optgroup label={t('dashboard.organization.ai.models.suits_grading', 'Good for grading')}>{grading.map(render)}</optgroup>
      {rest.length > 0 && <optgroup label={t('dashboard.organization.ai.engine.other_models', 'Other models')}>{rest.map(render)}</optgroup>}
    </>
  )
}

function ProviderChoice(props: {
  checked: boolean
  onSelect: () => void
  title: string
  hint: string
  manage?: React.ReactNode
}) {
  const { t } = useTranslation()
  const [open, setOpen] = React.useState(false)
  return (
    <li className={props.checked ? 'bg-violet-50/40' : ''}>
      <div className="flex items-center gap-3 px-4 py-3">
        <label className="flex min-w-0 flex-1 cursor-pointer items-center gap-3">
          <input type="radio" name="ai-provider" checked={props.checked} onChange={props.onSelect} className="accent-violet-600" />
          <span className="min-w-0">
            <span className="block truncate text-sm font-medium text-neutral-900">{props.title}</span>
            <span className="block truncate text-xs text-neutral-500">{props.hint}</span>
          </span>
        </label>
        {props.checked && (
          <Chip tone="emerald" icon={<Check size={11} />}>
            {t('dashboard.organization.ai.providers.in_use', 'In use')}
          </Chip>
        )}
        {props.manage && (
          <button
            type="button"
            onClick={() => setOpen(!open)}
            aria-expanded={open}
            className="flex items-center gap-1 rounded-lg px-2 py-1 text-xs font-medium text-neutral-600 hover:bg-neutral-100"
          >
            <Key size={12} />
            {t('dashboard.organization.ai.engine.manage', 'Key and models')}
            {open ? <CaretUp size={11} /> : <CaretDown size={11} />}
          </button>
        )}
      </div>
      {open && props.manage}
    </li>
  )
}

function ManagePanel(props: { provider: AiProvider; orgId: number; accessToken: string; onChanged: () => void; onRemoved: () => void }) {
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

  const reloadModels = async () => {
    setBusy(true)
    const found = await loadModelsFor(orgId, provider.id, accessToken)
    setBusy(false)
    if (found.error) return void toast.error(found.error)
    toast.success(t('dashboard.organization.ai.providers.fetched', 'Key works. {{count}} models found.', { count: found.count }))
    props.onChanged()
  }

  const remove = async () => {
    setBusy(true)
    const res = await deleteProvider(orgId, provider.id, accessToken)
    setBusy(false)
    if (!res.success) return void toast.error(t('dashboard.organization.ai.providers.remove_error', "The provider couldn't be removed."))
    props.onRemoved()
  }

  return (
    <div className="flex flex-col gap-3 border-t border-neutral-100 bg-neutral-50/60 px-4 py-3 ps-11">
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
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <Button size="sm" onClick={reloadModels} disabled={busy || !provider.has_key}>
          {t('dashboard.organization.ai.engine.reload_models', 'Test key and reload models')}
        </Button>
        {confirmRemove ? (
          <>
            <Button size="sm" variant="danger" onClick={remove} disabled={busy}>
              {t('dashboard.organization.ai.providers.confirm_remove', 'Confirm remove')}
            </Button>
            <Button size="sm" onClick={() => setConfirmRemove(false)}>{t('common.cancel', 'Cancel')}</Button>
          </>
        ) : (
          <Button size="sm" onClick={() => setConfirmRemove(true)} disabled={busy}>
            {t('dashboard.organization.ai.providers.remove', 'Remove')}
          </Button>
        )}
      </div>
    </div>
  )
}

/** Asks the provider for its models and stores them; the answer doubles as a key check. */
async function loadModelsFor(orgId: number, providerId: number, accessToken: string): Promise<{ count: number; error?: string }> {
  const listed = await fetchProviderModels(orgId, providerId, accessToken)
  if (!listed.success || !listed.data) return { count: 0, error: errorDetail(listed, "The provider's models couldn't be read.") }
  const saved = await updateProvider(orgId, providerId, { models: listed.data.models }, accessToken)
  if (!saved.success) return { count: 0, error: errorDetail(saved, "The provider's models couldn't be saved.") }
  return { count: listed.data.models.length }
}

function AddProviderForm(props: { orgId: number; accessToken: string; onCancel: () => void; onAdded: (id: number) => void }) {
  const { t } = useTranslation()
  const [presetId, setPresetId] = React.useState(PROVIDER_PRESETS[0].id)
  const preset = PROVIDER_PRESETS.find((p) => p.id === presetId) ?? PROVIDER_PRESETS[0]
  const [label, setLabel] = React.useState(preset.label)
  const [baseUrl, setBaseUrl] = React.useState(preset.baseUrl)
  const [apiKey, setApiKey] = React.useState('')
  const [busy, setBusy] = React.useState(false)
  const needsAddress = preset.kind === 'openai_compatible'
  const ready = !!label.trim() && !!apiKey.trim() && (!needsAddress || !!baseUrl.trim())

  const pick = (id: string) => {
    const next = PROVIDER_PRESETS.find((p) => p.id === id) ?? PROVIDER_PRESETS[0]
    setPresetId(next.id)
    setLabel(next.label)
    setBaseUrl(next.baseUrl)
  }

  const connect = async () => {
    setBusy(true)
    const res = await createProvider(
      props.orgId,
      { label, kind: preset.kind, base_url: needsAddress ? baseUrl : null, api_key: apiKey },
      props.accessToken
    )
    if (!res.success || !res.data) {
      setBusy(false)
      return void toast.error(errorDetail(res, t('dashboard.organization.ai.providers.add_error', "The provider couldn't be added.")))
    }
    const found = await loadModelsFor(props.orgId, res.data.id, props.accessToken)
    setBusy(false)
    if (found.error) toast(t('dashboard.organization.ai.engine.connected_no_models', 'Connected, but the models could not be listed: {{reason}} Type a model name instead.', { reason: found.error }))
    else toast.success(t('dashboard.organization.ai.engine.connected', 'Connected. {{count}} models found.', { count: found.count }))
    props.onAdded(res.data.id)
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
      {needsAddress ? (
        <label className="flex flex-col gap-1 text-xs font-medium text-neutral-600">
          {t('dashboard.organization.ai.providers.name', 'Name')}
          <input className={INPUT} value={label} onChange={(e) => setLabel(e.target.value)} />
        </label>
      ) : (
        <div />
      )}
      {needsAddress && (
        <label className="flex flex-col gap-1 text-xs font-medium text-neutral-600 sm:col-span-2">
          {t('dashboard.organization.ai.providers.address', 'API address (base URL)')}
          <input className={INPUT} value={baseUrl} onChange={(e) => setBaseUrl(e.target.value)} placeholder="https://api.example.com/v1" />
        </label>
      )}
      <label className="flex flex-col gap-1 text-xs font-medium text-neutral-600 sm:col-span-2">
        <span className="flex items-center justify-between">
          {t('dashboard.organization.ai.providers.key', 'API key')}
          {preset.keyUrl && (
            <a href={preset.keyUrl} target="_blank" rel="noreferrer" className="font-normal text-violet-700 hover:underline">
              {t('dashboard.organization.ai.engine.get_key', 'Where do I get one?')}
            </a>
          )}
        </span>
        <input className={INPUT} type="password" autoComplete="off" value={apiKey} onChange={(e) => setApiKey(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && ready && connect()} />
      </label>
      <div className="flex gap-2 sm:col-span-2">
        <Button variant="primary" onClick={connect} disabled={busy || !ready}>
          {busy ? t('dashboard.organization.ai.engine.connecting', 'Connecting…') : t('dashboard.organization.ai.providers.add', 'Connect provider')}
        </Button>
        <Button onClick={props.onCancel} disabled={busy}>{t('common.cancel', 'Cancel')}</Button>
      </div>
    </div>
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
