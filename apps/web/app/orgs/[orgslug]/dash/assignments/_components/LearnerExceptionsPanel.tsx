'use client'

import React from 'react'
import toast from 'react-hot-toast'
import { useTranslation } from 'react-i18next'
import { useQueryClient } from '@tanstack/react-query'
import { Clock } from '@/lib/icons'
import { Button, INPUT, TEXTAREA } from '@components/Dashboard/Shared/DashKit/DashKit'
import { grantExtension } from '@services/assessment/extensions'
import { releaseLearner } from '@services/assessment/requiredWork'
import { defaultExtensionValue, lateDuration, lateSummary } from '@/lib/assessment/deadline'
import { detailMessage } from '@services/utils/ts/requests'

type Props = {
  assignmentUuid: string
  courseUuid: string
  activityUuid: string
  userId: number
  /** Raw due text of the assignment, to start the extension a day after it. */
  dueDate?: string | null
  lateMinutes?: number | null
  latePenaltyPercent?: number | null
  accessToken: string
}

type Open = 'time' | 'release' | null

/**
 * What a teacher can do for one learner outside the normal rules: see how late
 * the hand-in was and what it cost, give more time, or let them past a
 * required exercise. Both actions need a reason, which is kept with the change.
 */
export default function LearnerExceptionsPanel(props: Props) {
  const { t } = useTranslation()
  const queryClient = useQueryClient()
  const late = lateSummary(props.lateMinutes, props.latePenaltyPercent)
  const [open, setOpen] = React.useState<Open>(null)
  const [until, setUntil] = React.useState(() => defaultExtensionValue(new Date(), props.dueDate ? new Date(props.dueDate) : null))
  const [reason, setReason] = React.useState('')
  const [saving, setSaving] = React.useState(false)

  const finish = async (work: () => Promise<{ success: boolean; data: any }>, doneMessage: string) => {
    setSaving(true)
    const res = await work()
    setSaving(false)
    if (!res.success) {
      toast.error(detailMessage(res.data?.detail, t('assessment.exceptions.error', "That couldn't be saved.")))
      return
    }
    toast.success(doneMessage)
    setOpen(null)
    setReason('')
    queryClient.invalidateQueries({ queryKey: ['assignment'] })
    queryClient.invalidateQueries({ queryKey: ['assessment'] })
    queryClient.invalidateQueries({ queryKey: ['course'] })
  }

  const giveTime = () =>
    finish(
      () => grantExtension(props.assignmentUuid, props.userId, { until: new Date(until).toISOString(), reason: reason.trim() }, props.accessToken),
      t('assessment.exceptions.time_given', 'More time given')
    )
  const release = () =>
    finish(
      () => releaseLearner(props.courseUuid, { user_id: props.userId, activity_uuid: props.activityUuid, reason: reason.trim() }, props.accessToken),
      t('assessment.exceptions.released', 'Learner released')
    )

  const duration = late ? lateDuration(late.minutes) : null

  return (
    <section className="mx-5 mt-4 rounded-2xl bg-white p-4 nice-shadow" data-testid="learner-exceptions">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="min-w-0 text-sm">
          {late && duration ? (
            <p className="flex items-center gap-1.5 font-semibold text-rose-700" data-testid="late-summary">
              <Clock size={14} />
              {duration.days > 0
                ? t('assessment.exceptions.late_days', { defaultValue: 'Handed in {{days}} d {{hours}} h late', days: duration.days, hours: duration.hours })
                : duration.hours > 0
                  ? t('assessment.exceptions.late_hours', { defaultValue: 'Handed in {{hours}} h {{minutes}} min late', hours: duration.hours, minutes: duration.minutes })
                  : t('assessment.exceptions.late_minutes', { defaultValue: 'Handed in {{minutes}} min late', minutes: duration.minutes })}
              {late.penaltyPercent > 0 && (
                <span className="font-normal text-neutral-500">
                  {' · '}{t('assessment.exceptions.penalty', { defaultValue: '{{percent}}% taken off', percent: late.penaltyPercent })}
                </span>
              )}
            </p>
          ) : (
            <p className="text-neutral-500">{t('assessment.exceptions.on_time', 'Handed in on time, or not yet handed in.')}</p>
          )}
        </div>
        <div className="flex gap-2">
          <Button size="sm" onClick={() => setOpen(open === 'time' ? null : 'time')}>
            {t('assessment.exceptions.give_time', 'Give more time')}
          </Button>
          <Button size="sm" onClick={() => setOpen(open === 'release' ? null : 'release')}>
            {t('assessment.exceptions.release', 'Release from required work')}
          </Button>
        </div>
      </div>

      {open && (
        <div className="mt-3 flex flex-col gap-2 border-t border-neutral-100 pt-3">
          {open === 'time' && (
            <label className="flex flex-col gap-1 text-xs font-semibold text-neutral-600">
              {t('assessment.exceptions.until', 'New deadline for this learner')}
              <input type="datetime-local" value={until} onChange={(e) => setUntil(e.target.value)} className={`${INPUT} sm:w-64`} />
            </label>
          )}
          <label className="flex flex-col gap-1 text-xs font-semibold text-neutral-600">
            {t('assessment.exceptions.reason', 'Reason (kept with the change)')}
            <textarea rows={2} value={reason} onChange={(e) => setReason(e.target.value)} className={TEXTAREA} />
          </label>
          <div className="flex justify-end gap-2">
            <Button size="sm" variant="ghost" onClick={() => setOpen(null)}>
              {t('assessment.exceptions.cancel', 'Cancel')}
            </Button>
            <Button size="sm" variant="primary" loading={saving} disabled={!reason.trim() || (open === 'time' && !until)} onClick={open === 'time' ? giveTime : release}>
              {t('assessment.exceptions.confirm', 'Confirm')}
            </Button>
          </div>
        </div>
      )}
    </section>
  )
}
