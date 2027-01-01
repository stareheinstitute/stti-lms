'use client'
import React, { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { ClipboardText } from '@/lib/icons'
import { DashPage, DashPageHeader } from '@/design'
import { BTN_SECONDARY_SM, Chip, ChipTone, EmptyState, INPUT } from '@components/Dashboard/Shared/DashKit/DashKit'
import { useClassApi } from '@components/Dashboard/Classes/useClassApi'
import { AuditEntry, getAuditEntries } from '@services/insight/insight'

const PAGE = 50
const OUTCOME_TONE: Record<AuditEntry['outcome'], ChipTone> = { success: 'emerald', denied: 'amber', failed: 'rose' }
const AREAS = ['', 'assignment', 'attendance', 'certificate', 'graduation', 'members', 'roles', 'rules', 'security', 'course', 'org', 'support'] as const

function Snapshot({ label, value }: { label: string; value: Record<string, unknown> | null }) {
  if (!value || Object.keys(value).length === 0) return null
  return (
    <div className="min-w-0">
      <p className="text-xs font-semibold text-neutral-500">{label}</p>
      <pre className="mt-1 max-h-40 overflow-auto whitespace-pre-wrap break-words rounded-lg bg-neutral-50 p-2 text-xs text-neutral-700">{JSON.stringify(value, null, 2)}</pre>
    </div>
  )
}

/**
 * Dashboard → Organization → Audit log: who changed what, with the value before
 * and after. Administrators only. Values that look like secrets were removed
 * before they were stored, and entries are kept for two years.
 */
export default function AuditLogPage() {
  const { t, i18n } = useTranslation()
  const { orgId, token, ready } = useClassApi()
  const [area, setArea] = useState('')
  const [outcome, setOutcome] = useState('')
  const [search, setSearch] = useState('')
  const [offset, setOffset] = useState(0)
  const [open, setOpen] = useState<number | null>(null)
  const { data, isLoading, error } = useQuery({
    queryKey: ['audit-log', orgId, area, outcome, search, offset],
    queryFn: () => getAuditEntries(orgId, { action: area, outcome, search, offset }, token),
    enabled: ready,
    retry: false,
  })
  const reset = <T,>(set: (value: T) => void) => (value: T) => { set(value); setOffset(0) }

  return (
    <DashPage bottom="xl">
      <DashPageHeader
        breadcrumbs={[{ label: t('insight.audit.title', 'Audit log'), href: '/dash/org/audit', icon: <ClipboardText size={14} /> }]}
        title={t('insight.audit.title', 'Audit log')}
        subtitle={t('insight.audit.subtitle', 'Who changed grades, attendance, roles, certificates and settings. Kept for {{days}} days.', { days: data?.retention_days ?? 730 })}
      />
      {data && data.failed_writes > 0 && (
        <p role="alert" className="mt-4 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
          {t('insight.audit.failed_writes', '{{count}} events could not be recorded since the last restart. The actions themselves went through.', { count: data.failed_writes })}
        </p>
      )}
      <div className="mt-4 flex flex-wrap gap-2">
        <select aria-label={t('insight.audit.area', 'Area')} className={INPUT} value={area} onChange={(e) => reset(setArea)(e.target.value)}>
          {AREAS.map((a) => <option key={a} value={a}>{a ? a : t('insight.audit.all_areas', 'All areas')}</option>)}
        </select>
        <select aria-label={t('insight.audit.outcome', 'Outcome')} className={INPUT} value={outcome} onChange={(e) => reset(setOutcome)(e.target.value)}>
          <option value="">{t('insight.audit.all_outcomes', 'Any outcome')}</option>
          <option value="success">{t('insight.audit.success', 'Succeeded')}</option>
          <option value="denied">{t('insight.audit.denied', 'Denied')}</option>
          <option value="failed">{t('insight.audit.failed', 'Failed')}</option>
        </select>
        <input className={INPUT} value={search} onChange={(e) => reset(setSearch)(e.target.value)} placeholder={t('insight.audit.search', 'Search by person or target')} aria-label={t('insight.audit.search', 'Search by person or target')} />
      </div>
      {error ? (
        <p className="mt-6 text-sm text-rose-600">{t('insight.audit.forbidden', 'Only administrators can read the audit log.')}</p>
      ) : isLoading ? null : !data || data.entries.length === 0 ? (
        <EmptyState icon={<ClipboardText size={20} />} title={t('insight.audit.empty', 'Nothing recorded for these filters')} />
      ) : (
        <ul className="mt-4 divide-y divide-neutral-100 rounded-2xl border border-neutral-200 bg-white" data-testid="audit-list">
          {data.entries.map((entry) => (
            <li key={entry.id} className="px-4 py-3">
              <button type="button" className="flex w-full flex-wrap items-center justify-between gap-2 text-start" aria-expanded={open === entry.id} onClick={() => setOpen(open === entry.id ? null : entry.id)}>
                <span className="min-w-0">
                  <span className="text-sm font-semibold text-neutral-900" dir="auto">{entry.actor}</span>
                  <span className="ms-2 font-mono text-xs text-neutral-600">{entry.action}</span>
                  {entry.target_name && <span className="ms-2 text-sm text-neutral-500" dir="auto">{entry.target_name}</span>}
                </span>
                <span className="flex items-center gap-2 text-xs text-neutral-500">
                  {entry.outcome !== 'success' && <Chip tone={OUTCOME_TONE[entry.outcome]}>{entry.outcome}</Chip>}
                  <time dateTime={entry.at}>{new Date(entry.at).toLocaleString(i18n.language)}</time>
                </span>
              </button>
              {open === entry.id && (
                <div className="mt-3 grid gap-3 sm:grid-cols-2">
                  {entry.reason && <p className="text-sm text-neutral-700 sm:col-span-2" dir="auto">{entry.reason}</p>}
                  <Snapshot label={t('insight.audit.before', 'Before')} value={entry.before} />
                  <Snapshot label={t('insight.audit.after', 'After')} value={entry.after} />
                  <Snapshot label={t('insight.audit.details', 'Details')} value={entry.details} />
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
      {data && data.total > PAGE && (
        <div className="mt-4 flex items-center justify-between text-sm text-neutral-500">
          <span>{t('insight.gradebook.showing', '{{from}}–{{to}} of {{total}}', { from: offset + 1, to: Math.min(offset + PAGE, data.total), total: data.total })}</span>
          <span className="flex gap-2">
            <button type="button" className={BTN_SECONDARY_SM} disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE))}>{t('common.previous', 'Previous')}</button>
            <button type="button" className={BTN_SECONDARY_SM} disabled={offset + PAGE >= data.total} onClick={() => setOffset(offset + PAGE)}>{t('common.next', 'Next')}</button>
          </span>
        </div>
      )}
    </DashPage>
  )
}
