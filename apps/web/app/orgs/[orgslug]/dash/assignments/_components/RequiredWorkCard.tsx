'use client'

import React from 'react'
import toast from 'react-hot-toast'
import { useTranslation } from 'react-i18next'
import { useQueryClient } from '@tanstack/react-query'
import { ClipboardText } from '@/lib/icons'
import { Switch } from '@components/ui/switch'
import { Button, INPUT, SectionCard, SettingRow } from '@components/Dashboard/Shared/DashKit/DashKit'
import { getActivity, updateActivity } from '@services/courses/activities'
import {
  MAX_WEIGHT,
  MIN_WEIGHT,
  readRequirementFlags,
  withRequirementFlags,
  workKindOf,
  type RequirementFlags,
} from '@/lib/assessment/requirements'

type Props = {
  activityUuid: string
  taskTypes: string[]
  accessToken: string
}

/**
 * What this assignment asks of learners in the course: hand it in to continue,
 * how much it counts, and whether graduation can ask for it as a checkpoint or
 * the final project. A quiz is practice: it can be required to continue, but
 * it never counts towards the result, so it has no weight.
 *
 * It saves on its own because the flags live on the activity, not the assignment.
 */
export default function RequiredWorkCard({ activityUuid, taskTypes, accessToken }: Props) {
  const { t } = useTranslation()
  const queryClient = useQueryClient()
  const kind = workKindOf(taskTypes)
  const [details, setDetails] = React.useState<Record<string, any> | null>(null)
  const [flags, setFlags] = React.useState<RequirementFlags | null>(null)
  const [saving, setSaving] = React.useState(false)

  React.useEffect(() => {
    let cancelled = false
    getActivity(activityUuid, null, accessToken).then((activity: any) => {
      if (cancelled || !activity) return
      setDetails(activity.details ?? {})
      setFlags(readRequirementFlags(activity.details))
    })
    return () => {
      cancelled = true
    }
  }, [activityUuid, accessToken])

  if (!flags) return null

  const saved = readRequirementFlags(details)
  const dirty = JSON.stringify(saved) !== JSON.stringify(flags)
  const change = (patch: Partial<RequirementFlags>) => setFlags({ ...flags, ...patch })

  const save = async () => {
    setSaving(true)
    const next = withRequirementFlags(details, flags, kind)
    const res = await updateActivity({ details: next }, activityUuid, accessToken)
    setSaving(false)
    if (!res.success) {
      toast.error(t('assessment.required.save_error', "The requirement couldn't be saved."))
      return
    }
    setDetails(next)
    toast.success(t('assessment.required.saved', 'Requirement saved'))
    queryClient.invalidateQueries({ queryKey: ['course'] })
    queryClient.invalidateQueries({ queryKey: ['assessment'] })
  }

  return (
    <SectionCard
      icon={<ClipboardText size={18} />}
      title={t('assessment.required.title', 'Required work')}
      description={t(
        'assessment.required.description',
        'Make learners hand this in before the next lessons open. Quizzes are practice and never count towards the course result; mini projects do.'
      )}
      bodyClassName='px-5 pb-5 pt-4 divide-y divide-neutral-100'
      actions={
        <Button variant='primary' size='sm' onClick={save} disabled={!dirty || saving}>
          {t('assessment.required.save', 'Save')}
        </Button>
      }
    >
      <SettingRow
        title={t('assessment.required.continue_label', 'Required to continue')}
        description={
          kind === 'quiz'
            ? t('assessment.required.continue_quiz_hint', 'Learners must submit this quiz to move on. Their score is not counted towards the result.')
            : t('assessment.required.continue_project_hint', 'Learners must submit this mini project to move on, and it counts towards the result.')
        }
        control={<Switch checked={flags.required} onCheckedChange={(on) => change({ required: on })} />}
      />
      {flags.required && kind === 'project' && (
        <SettingRow
          title={t('assessment.required.weight_label', 'Weight in the course result')}
          description={t('assessment.required.weight_hint', 'A project of weight 20 counts twice as much as one of weight 10.')}
          control={
            <input
              type='number'
              min={MIN_WEIGHT}
              max={MAX_WEIGHT}
              value={flags.weight}
              onChange={(e) => change({ weight: Number(e.target.value) })}
              className={`${INPUT} w-24 text-center`}
              aria-label={t('assessment.required.weight_label', 'Weight in the course result')}
            />
          }
        />
      )}
      <SettingRow
        title={t('assessment.required.checkpoint_label', 'Checkpoint')}
        description={t('assessment.required.checkpoint_hint', 'Graduation can ask for every checkpoint to be done.')}
        control={<Switch checked={flags.isCheckpoint} onCheckedChange={(on) => change({ isCheckpoint: on })} />}
      />
      <SettingRow
        title={t('assessment.required.final_label', 'Final project')}
        description={t('assessment.required.final_hint', 'Graduation can ask for the final project to be handed in.')}
        control={<Switch checked={flags.isFinal} onCheckedChange={(on) => change({ isFinal: on })} />}
      />
    </SectionCard>
  )
}
