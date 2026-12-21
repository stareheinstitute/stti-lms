'use client'

import React from 'react'
import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { Users } from '@/lib/icons'
import { useLHSession } from '@components/Contexts/LHSessionContext'
import { getGroupWork } from '@services/assessment/projectGroups'
import { queryKeys } from '@/lib/query/keys'

/**
 * Shown on a group assignment: which group the learner works in, who is in it,
 * and who handed in for the group. A learner with no group is told to ask their
 * teacher (the API refuses to let them hand in alone).
 */
export default function GroupWorkNotice({ assignmentUuid, userId }: { assignmentUuid: string; userId?: number }) {
  const { t } = useTranslation()
  const session = useLHSession() as any
  const accessToken = session?.data?.tokens?.access_token
  const { data, error } = useQuery({
    queryKey: queryKeys.assessment.groupWork(assignmentUuid),
    queryFn: () => getGroupWork(assignmentUuid, accessToken),
    enabled: !!assignmentUuid && !!accessToken,
    retry: false,
    staleTime: 30_000,
  })

  if (error) {
    return (
      <div role="status" data-testid="group-missing" className="flex items-start gap-3 rounded-2xl border border-amber-200/70 bg-amber-50/70 p-4">
        <Users size={18} className="mt-0.5 shrink-0 text-amber-600" />
        <p className="text-sm text-amber-800">
          {t('assessment.groups.not_in_group', 'This is group work. Ask your teacher to put you in a group before you start.')}
        </p>
      </div>
    )
  }
  if (!data) return null

  const handedInBy = data.group.members.find((member) => member.user_id === data.handed_in_by)
  return (
    <div data-testid="group-notice" className="flex items-start gap-3 rounded-2xl border border-neutral-200 bg-white p-4">
      <Users size={18} className="mt-0.5 shrink-0 text-neutral-500" />
      <div className="min-w-0 text-sm">
        <p className="font-semibold text-neutral-900" dir="auto">
          {t('assessment.groups.you_work_in', { defaultValue: 'You work in {{name}}', name: data.group.name })}
        </p>
        <p className="mt-0.5 text-neutral-600" dir="auto">
          {data.group.members.map((member) => (member.user_id === userId ? t('assessment.groups.you', 'You') : member.name)).join(' · ')}
        </p>
        <p className="mt-1 text-xs text-neutral-500">
          {handedInBy
            ? t('assessment.groups.handed_in_by', { defaultValue: 'Handed in by {{name}} for the whole group.', name: handedInBy.name })
            : t('assessment.groups.one_hand_in', 'One person hands in for the whole group, and everyone gets the same grade.')}
        </p>
      </div>
    </div>
  )
}
