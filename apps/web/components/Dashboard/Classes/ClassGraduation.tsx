'use client'
import React, { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { BTN_SECONDARY_SM, Chip, ChipTone, ConfirmDialog, INPUT, SectionCard, TEXTAREA } from '@components/Dashboard/Shared/DashKit/DashKit'
import { ClassDetail } from '@services/classes/classes'
import {
  GraduationException, GraduationStage, OverviewRow, approveException, cancelException, getClassExceptions, getOverview,
  issueNow, keepCertificate, rejectException, requestException, restoreCertificate, revokeCertificate,
} from '@services/graduation/graduation'
import { useClassApi } from './useClassApi'

const MIN_EXCEPTION_REASON = 30
const STAGE_TONE: Record<GraduationStage, ChipTone> = {
  certified: 'emerald', revoked: 'rose', ready: 'emerald', waiting_for_class_end: 'sky', in_progress: 'amber',
}

type Pending =
  | { kind: 'exception'; row: OverviewRow }
  | { kind: 'revoke'; row: OverviewRow }
  | { kind: 'restore'; row: OverviewRow }
  | { kind: 'approve'; exception: GraduationException }
  | { kind: 'reject'; exception: GraduationException }

/**
 * Who can graduate, who is waiting and who needs a decision. Exceptions (a
 * certificate for a student who has not met every rule) are requested here by
 * the class's staff and decided by an administrator, who must retype the
 * student's username; the server refuses anything else.
 */
export default function ClassGraduation({ klass }: { klass: ClassDetail }) {
  const { t } = useTranslation()
  const { token, busy, change, ready } = useClassApi()
  const queryClient = useQueryClient()
  const [pending, setPending] = useState<Pending | null>(null)
  const [text, setText] = useState('')
  const [confirmation, setConfirmation] = useState('')

  const overview = useQuery({ queryKey: ['classes-area', 'graduation', klass.class_uuid], queryFn: () => getOverview(klass.class_uuid, 0, token), enabled: ready })
  const exceptions = useQuery({ queryKey: ['classes-area', 'graduation-exceptions', klass.class_uuid], queryFn: () => getClassExceptions(klass.class_uuid, token), enabled: ready })

  const refresh = () => queryClient.invalidateQueries({ queryKey: ['classes-area'] })
  const act = async (work: () => Promise<unknown>) => { if ((await change(work)) !== undefined) await refresh() }
  const close = () => { setPending(null); setText(''); setConfirmation('') }

  if (klass.target.kind === 'path') {
    return (
      <SectionCard title={t('graduation.title', 'Graduation')}>
        <p className="text-sm text-neutral-500">{t('graduation.path_class', 'This class follows a path. Its certificate follows the path’s own rules.')}</p>
      </SectionCard>
    )
  }

  const rows = overview.data?.students ?? []
  const waitingRequests = (exceptions.data ?? []).filter((e) => e.status === 'pending')
  const reasonTooShort = pending?.kind === 'exception' && text.trim().length < MIN_EXCEPTION_REASON

  const confirmPending = async () => {
    if (!pending) return
    const token_ = token
    if (pending.kind === 'exception') await act(() => requestException(klass.class_uuid, pending.row.user_id, text.trim(), token_))
    if (pending.kind === 'revoke' && pending.row.certificate) await act(() => revokeCertificate(pending.row.certificate!.certificate_uuid, text.trim(), token_))
    if (pending.kind === 'restore' && pending.row.certificate) await act(() => restoreCertificate(pending.row.certificate!.certificate_uuid, text.trim(), token_))
    if (pending.kind === 'approve') await act(() => approveException(pending.exception.override_uuid, confirmation.trim(), text.trim(), token_))
    if (pending.kind === 'reject') await act(() => rejectException(pending.exception.override_uuid, text.trim(), token_))
    close()
  }

  const titles: Record<Pending['kind'], string> = {
    exception: t('graduation.exception.title', 'Ask for a graduation exception'),
    revoke: t('graduation.revoke.title', 'Revoke this certificate'),
    restore: t('graduation.restore.title', 'Restore this certificate'),
    approve: t('graduation.approve.title', 'Approve this exception'),
    reject: t('graduation.reject.title', 'Reject this exception'),
  }
  const who = pending ? (pending.kind === 'approve' || pending.kind === 'reject' ? pending.exception.student : pending.row.name) : ''

  return (
    <>
      <SectionCard title={t('graduation.title', 'Graduation')}>
        <p className="mb-3 max-w-2xl text-sm text-neutral-500">
          {overview.data?.certificate_set_up === false
            ? t('graduation.no_certificate', 'This course has no certificate set up, so nobody can be certified yet.')
            : t('graduation.class_hint', 'Students are certified when they meet the class’s graduation rules. Anyone who has not can only be certified through an exception, which an administrator must approve.')}
        </p>
        {(overview.data?.warnings ?? []).map((warning) => (
          <p key={warning} className="mb-1 text-xs text-amber-700">{warning}</p>
        ))}
        <ul className="divide-y divide-neutral-100" data-testid="graduation-students">
          {rows.map((row) => (
            <li key={row.user_id} className="flex flex-wrap items-start gap-3 py-3 text-sm">
              <span className="min-w-0 flex-1">
                <span className="block truncate font-semibold text-neutral-900" dir="auto">{row.name}</span>
                {row.unmet.map((item) => (
                  <span key={item.key} className="block text-xs text-neutral-500" dir="auto">{item.label}: {item.detail}</span>
                ))}
                {row.needs_review && <span className="block text-xs font-semibold text-amber-700">{t('graduation.needs_review', 'A grade changed after this certificate was issued. Keep it or revoke it.')}</span>}
                {row.certificate?.issued_by_exception && <span className="block text-xs text-neutral-500">{t('graduation.by_exception', 'Issued through an exception')}</span>}
              </span>
              <Chip tone={STAGE_TONE[row.stage]}>{t(`graduation.stage.${row.stage}`)}</Chip>
              {row.exception_pending && <Chip tone="violet">{t('graduation.exception.waiting', 'Exception waiting')}</Chip>}
              <span className="flex flex-wrap gap-2">
                {row.stage === 'waiting_for_class_end' && (
                  <button type="button" disabled={busy} className={BTN_SECONDARY_SM} onClick={() => act(() => issueNow(klass.class_uuid, row.user_id, token))}>
                    {t('graduation.issue_now', 'Issue now')}
                  </button>
                )}
                {row.stage === 'in_progress' && !row.exception_pending && (
                  <button type="button" disabled={busy} className={BTN_SECONDARY_SM} onClick={() => setPending({ kind: 'exception', row })}>
                    {t('graduation.exception.ask', 'Ask for exception')}
                  </button>
                )}
                {row.needs_review && row.certificate && (
                  <button type="button" disabled={busy} className={BTN_SECONDARY_SM} onClick={() => act(() => keepCertificate(row.certificate!.certificate_uuid, token))}>
                    {t('graduation.keep', 'Keep it')}
                  </button>
                )}
                {row.stage === 'certified' && (
                  <button type="button" disabled={busy} className={BTN_SECONDARY_SM} onClick={() => setPending({ kind: 'revoke', row })}>
                    {t('graduation.revoke.action', 'Revoke')}
                  </button>
                )}
                {row.stage === 'revoked' && (
                  <button type="button" disabled={busy} className={BTN_SECONDARY_SM} onClick={() => setPending({ kind: 'restore', row })}>
                    {t('graduation.restore.action', 'Restore')}
                  </button>
                )}
              </span>
            </li>
          ))}
        </ul>
        {overview.data && rows.length === 0 && <p className="text-sm text-neutral-500">{t('graduation.no_students', 'No students yet.')}</p>}
        {(overview.data?.total ?? 0) > rows.length && (
          <p className="mt-2 text-xs text-neutral-500">{t('graduation.first_page', { defaultValue: 'Showing the first {{count}} of {{total}} students.', count: rows.length, total: overview.data?.total })}</p>
        )}
      </SectionCard>

      {waitingRequests.length > 0 && (
        <SectionCard title={t('graduation.exception.list_title', 'Exceptions waiting for a decision')}>
          <ul className="divide-y divide-neutral-100">
            {waitingRequests.map((request) => (
              <li key={request.override_uuid} className="py-3 text-sm">
                <p className="font-semibold text-neutral-900" dir="auto">{request.student}</p>
                <p className="text-xs text-neutral-500" dir="auto">{t('graduation.exception.asked_by', { defaultValue: 'Asked by {{name}}', name: request.requested_by })}</p>
                <p className="mt-1 text-neutral-700" dir="auto">{request.reason}</p>
                <span className="mt-2 flex flex-wrap gap-2">
                  <button type="button" disabled={busy} className={BTN_SECONDARY_SM} onClick={() => setPending({ kind: 'approve', exception: request })}>{t('graduation.approve.action', 'Approve')}</button>
                  <button type="button" disabled={busy} className={BTN_SECONDARY_SM} onClick={() => setPending({ kind: 'reject', exception: request })}>{t('graduation.reject.action', 'Reject')}</button>
                  <button type="button" disabled={busy} className={BTN_SECONDARY_SM} onClick={() => act(() => cancelException(request.override_uuid, token))}>{t('graduation.exception.cancel', 'Withdraw')}</button>
                </span>
              </li>
            ))}
          </ul>
        </SectionCard>
      )}

      <ConfirmDialog
        open={pending !== null}
        onOpenChange={(open) => { if (!open) close() }}
        title={pending ? `${titles[pending.kind]}: ${who}` : ''}
        confirmLabel={pending ? titles[pending.kind] : ''}
        tone="danger"
        onConfirm={async () => {
          if (pending?.kind === 'exception' && reasonTooShort) return
          await confirmPending()
        }}
        message={
          <div className="flex flex-col gap-3 text-left">
            {pending?.kind === 'exception' && (
              <p className="text-sm text-neutral-600">{t('graduation.exception.explain', { defaultValue: 'Explain why {{name}} should be certified without meeting every rule. An administrator will review it. Write at least {{min}} characters.', name: who, min: MIN_EXCEPTION_REASON })}</p>
            )}
            {pending?.kind === 'approve' && (
              <>
                <p className="text-sm text-neutral-600" dir="auto">{pending.exception.reason}</p>
                <label className="text-sm font-semibold text-neutral-800">
                  {t('graduation.approve.confirm_label', 'Type the student’s username to confirm')}
                  <input className={`${INPUT} mt-1`} value={confirmation} onChange={(e) => setConfirmation(e.target.value)} autoComplete="off" />
                </label>
              </>
            )}
            <label className="text-sm font-semibold text-neutral-800">
              {pending?.kind === 'approve' ? t('graduation.approve.note', 'Note (required if you asked for it yourself)') : t('graduation.reason', 'Reason')}
              <textarea className={`${TEXTAREA} mt-1`} rows={3} value={text} onChange={(e) => setText(e.target.value)} maxLength={1000} />
            </label>
          </div>
        }
      />
    </>
  )
}
