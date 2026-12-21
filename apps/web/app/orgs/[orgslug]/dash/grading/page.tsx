'use client'

import React from 'react'
import Link from 'next/link'
import toast from 'react-hot-toast'
import { useTranslation } from 'react-i18next'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowsClockwise, CheckCircle, ClipboardText, Clock, WarningCircle } from '@/lib/icons'
import { DashPage, DashPageHeader } from '@/design'
import { Button, Chip, EmptyState, formatRelative, type ChipTone } from '@components/Dashboard/Shared/DashKit/DashKit'
import { useLHSession } from '@components/Contexts/LHSessionContext'
import { useOrg } from '@components/Contexts/OrgContext'
import { getUriWithOrg } from '@services/config/config'
import { asArray } from '@services/utils/ts/requests'
import { getWaitingHandIns, retryHandIn, type WaitingHandIn } from '@services/assessment/grading'
import { queryKeys } from '@/lib/query/keys'
import { canRetry, queueStateOf, sortQueue, type QueueState } from '@/lib/assessment/gradingQueue'

const STATE_TONE: Record<QueueState, ChipTone> = {
  needs_teacher: 'rose',
  suggestion_ready: 'emerald',
  queued: 'sky',
  manual: 'neutral',
}

/**
 * Dashboard → Grading: every hand-in still waiting for a grade in the courses
 * the signed-in teacher can edit. Hand-ins the AI could not grade come first,
 * with the reason it gave and a button to put them back on the queue.
 */
export default function GradingQueuePage() {
  const { t, i18n } = useTranslation()
  const session = useLHSession() as any
  const org = useOrg() as any
  const queryClient = useQueryClient()
  const accessToken = session?.data?.tokens?.access_token
  const [retrying, setRetrying] = React.useState<string | null>(null)

  const { data, isLoading } = useQuery({
    queryKey: queryKeys.assessment.waiting(org?.id),
    queryFn: async () => sortQueue(asArray<WaitingHandIn>((await getWaitingHandIns(org.id, accessToken)).data)),
    enabled: !!org?.id && !!accessToken,
    refetchInterval: 60_000,
  })
  const rows = data ?? []

  const stateLabel: Record<QueueState, string> = {
    needs_teacher: t('assessment.queue.state_needs_teacher', 'Needs you'),
    suggestion_ready: t('assessment.queue.state_suggestion', 'AI suggestion ready'),
    queued: t('assessment.queue.state_queued', 'Waiting for the AI'),
    manual: t('assessment.queue.state_manual', 'To grade'),
  }

  const retry = async (row: WaitingHandIn) => {
    const key = `${row.assignment_uuid}:${row.user_id}`
    setRetrying(key)
    const res = await retryHandIn(row.assignment_uuid, row.user_id, accessToken)
    setRetrying(null)
    if (!res.success) {
      toast.error(t('assessment.queue.retry_error', "That hand-in couldn't be put back on the queue."))
      return
    }
    toast.success(t('assessment.queue.retry_ok', 'Back on the queue'))
    queryClient.invalidateQueries({ queryKey: queryKeys.assessment.waiting(org.id) })
  }

  return (
    <DashPage bottom="xl">
      <DashPageHeader
        breadcrumbs={[{ label: t('assessment.queue.title', 'Grading'), href: '/dash/grading', icon: <ClipboardText size={14} /> }]}
        title={t('assessment.queue.title', 'Grading')}
        subtitle={t('assessment.queue.subtitle', 'Hand-ins waiting for a grade. The AI never replaces your grade; it only suggests one.')}
      />
      {isLoading ? null : rows.length === 0 ? (
        <EmptyState
          icon={<CheckCircle size={20} />}
          title={t('assessment.queue.empty_title', 'Nothing waiting')}
          description={t('assessment.queue.empty_description', 'Every hand-in in your courses has a grade.')}
        />
      ) : (
        <ul className="mt-6 divide-y divide-neutral-100 rounded-2xl border border-neutral-200 bg-white" data-testid="grading-queue">
          {rows.map((row) => {
            const state = queueStateOf(row)
            const key = `${row.assignment_uuid}:${row.user_id}`
            return (
              <li key={key} className="flex flex-wrap items-center justify-between gap-3 px-4 py-3" data-state={state}>
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="truncate text-sm font-semibold text-neutral-900" dir="auto">{row.learner}</span>
                    <Chip tone={STATE_TONE[state]} icon={state === 'needs_teacher' ? <WarningCircle size={12} /> : state === 'queued' ? <Clock size={12} /> : undefined}>
                      {stateLabel[state]}
                    </Chip>
                  </div>
                  <p className="mt-0.5 truncate text-xs text-neutral-500" dir="auto">
                    {row.assignment_title} · {formatRelative(row.handed_in_at, i18n.language || 'en')}
                  </p>
                  {row.ai_error && (
                    <p className="mt-1 text-xs text-rose-700" data-testid="grading-reason">{row.ai_error}</p>
                  )}
                </div>
                <div className="flex shrink-0 items-center gap-2">
                  {canRetry(row) && (
                    <Button
                      size="sm"
                      icon={<ArrowsClockwise size={14} />}
                      loading={retrying === key}
                      onClick={() => retry(row)}
                    >
                      {t('assessment.queue.retry', 'Retry')}
                    </Button>
                  )}
                  <Link
                    href={getUriWithOrg(org?.slug, `/dash/assignments/${row.assignment_uuid.replace('assignment_', '')}`)}
                    className="inline-flex h-8 items-center rounded-lg bg-neutral-900 px-3 text-xs font-semibold text-white hover:bg-neutral-800"
                  >
                    {t('assessment.queue.open', 'Open')}
                  </Link>
                </div>
              </li>
            )
          })}
        </ul>
      )}
    </DashPage>
  )
}
