'use client'

import React from 'react'
import toast from 'react-hot-toast'
import { useTranslation } from 'react-i18next'
import { useQueryClient } from '@tanstack/react-query'
import { Lock } from '@/lib/icons'
import { getActivity, updateActivity } from '@services/courses/activities'
import { queryKeys } from '@/lib/query/keys'
import { useRequiredExercises } from '@components/Hooks/useRequiredExercises'

type Props = { courseUuid: string; activityUuid: string; accessToken: string }

/**
 * The "required to continue" switch for an assignment row in the course
 * editor, with a badge saying what it counts as: quizzes are practice, mini
 * projects carry a weight. Authors can also set the weight and the checkpoint
 * and final-project marks on the assignment's own settings page.
 *
 * Only `required` changes here; the activity's other details are kept as they are.
 */
export default function RequiredWorkToggle({ courseUuid, activityUuid, accessToken }: Props) {
  const { t } = useTranslation()
  const queryClient = useQueryClient()
  const required = useRequiredExercises(courseUuid).find((item) => item.activity_uuid === activityUuid)
  const [busy, setBusy] = React.useState(false)

  const toggle = async () => {
    setBusy(true)
    const activity: any = await getActivity(activityUuid, null, accessToken)
    const res = activity
      ? await updateActivity({ details: { ...(activity.details ?? {}), required: !required } }, activityUuid, accessToken)
      : { success: false }
    setBusy(false)
    if (!res.success) {
      toast.error(t('assessment.required.save_error', "The requirement couldn't be saved."))
      return
    }
    await queryClient.invalidateQueries({ queryKey: queryKeys.assessment.requiredExercises(courseUuid) })
  }

  const detail = !required
    ? null
    : required.kind === 'quiz'
      ? t('assessment.required.badge_practice', 'practice')
      : required.weight != null
        ? t('assessment.required.badge_weight', 'weight {{weight}}', { weight: required.weight })
        : null

  return (
    <button
      type="button"
      onClick={toggle}
      disabled={busy}
      aria-pressed={!!required}
      title={required
        ? t('assessment.required.toggle_off', 'Required: learners must hand this in to continue. Click to make it optional.')
        : t('assessment.required.toggle_on', 'Optional. Click to require a hand-in before later lessons open.')}
      className={`flex items-center gap-1 h-6 px-2.5 rounded-full text-[11px] font-semibold transition-colors ${busy ? 'opacity-50 cursor-not-allowed' : 'cursor-pointer'} ${
        required ? 'bg-amber-50 text-amber-700 hover:bg-amber-100' : 'bg-neutral-100 text-neutral-500 hover:bg-neutral-200 hover:text-neutral-700'
      }`}
    >
      <Lock size={10} />
      <span>
        {required
          ? `${t('assessment.required.badge', 'Required')}${detail ? ` · ${detail}` : ''}`
          : t('assessment.required.badge_optional', 'Optional')}
      </span>
    </button>
  )
}
