'use client'
import React, { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { BTN_SECONDARY, BTN_SECONDARY_SM, INPUT, SectionCard } from '@components/Dashboard/Shared/DashKit/DashKit'
import { ClassDetail } from '@services/classes/classes'
import { allocateGroups, createGroup, getClassGroups, setGroupMembers } from '@services/assessment/projectGroups'
import { queryKeys } from '@/lib/query/keys'
import { idsWithMember, idsWithoutMember, realGroups, ungroupedMembers } from '@/lib/assessment/groups'
import { useClassApi } from './useClassApi'

/**
 * Project groups of a class: who works with whom on group assignments. A
 * student is in one group per class; whoever has none yet waits in "No group
 * yet" and can be placed by hand or split into groups at random.
 */
export default function ClassGroups({ klass }: { klass: ClassDetail }) {
  const { t } = useTranslation()
  const { token, busy, change, ready } = useClassApi()
  const [name, setName] = useState('')
  const { data: groups } = useQuery({
    queryKey: queryKeys.assessment.groups(klass.class_uuid),
    queryFn: () => getClassGroups(klass.class_uuid, token),
    enabled: ready,
  })

  const queryClient = useQueryClient()
  // `change` refreshes the class area; the group list has its own key.
  const run = async <T,>(work: () => Promise<T>) => {
    const result = await change(work)
    if (result !== undefined) await queryClient.invalidateQueries({ queryKey: queryKeys.assessment.groups(klass.class_uuid) })
    return result
  }

  const loaded = groups ?? []
  const waiting = ungroupedMembers(loaded)
  const teams = realGroups(loaded)

  const add = async (event: React.FormEvent) => {
    event.preventDefault()
    if ((await run(() => createGroup(klass.class_uuid, name.trim(), [], token))) !== undefined) setName('')
  }

  return (
    <>
      <SectionCard title={t('assessment.groups.title', 'Group work')}>
        <p className="mb-3 max-w-2xl text-sm text-neutral-500">
          {t('assessment.groups.class_hint', 'Students work in one group for the whole class. A group hands in once and every member gets the same grade; you can still change one member afterwards.')}
        </p>
        <form onSubmit={add} className="flex gap-2">
          <input
            required
            className={INPUT}
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder={t('assessment.groups.new_placeholder', 'Group name, e.g. Team 1')}
            aria-label={t('assessment.groups.new_placeholder', 'Group name, e.g. Team 1')}
          />
          <button type="submit" disabled={busy || !name.trim()} className={`${BTN_SECONDARY} shrink-0`}>
            {t('assessment.groups.add', 'Add group')}
          </button>
          <button
            type="button"
            disabled={busy || waiting.length === 0}
            onClick={() => run(() => allocateGroups(klass.class_uuid, token))}
            className={`${BTN_SECONDARY} shrink-0`}
          >
            {t('assessment.groups.allocate', 'Split the rest at random')}
          </button>
        </form>
      </SectionCard>

      {teams.map((group) => (
        <SectionCard key={group.group_uuid} title={group.name}>
          {group.members.length === 0 ? (
            <p className="text-sm text-neutral-500">{t('assessment.groups.empty_group', 'No one in this group yet.')}</p>
          ) : (
            <ul className="divide-y divide-neutral-100" data-testid="group-members">
              {group.members.map((member) => (
                <li key={member.user_id} className="flex items-center gap-3 py-2 text-sm">
                  <span className="min-w-0 flex-1 truncate font-semibold text-neutral-900" dir="auto">{member.name}</span>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => run(() => setGroupMembers(group.group_uuid as string, idsWithoutMember(group, member.user_id), token))}
                    className={BTN_SECONDARY_SM}
                  >
                    {t('classes_area.remove', 'Remove')}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </SectionCard>
      ))}

      <SectionCard title={t('assessment.groups.no_group', 'No group yet')}>
        {waiting.length === 0 ? (
          <p className="text-sm text-neutral-500">{t('assessment.groups.everyone_placed', 'Every student is in a group.')}</p>
        ) : (
          <ul className="divide-y divide-neutral-100" data-testid="ungrouped-students">
            {waiting.map((student) => (
              <li key={student.user_id} className="flex items-center gap-3 py-2 text-sm">
                <span className="min-w-0 flex-1 truncate font-semibold text-neutral-900" dir="auto">{student.name}</span>
                <select
                  defaultValue=""
                  disabled={busy || teams.length === 0}
                  aria-label={t('assessment.groups.move_to', { defaultValue: 'Put {{name}} in a group', name: student.name })}
                  onChange={(e) => {
                    const target = teams.find((group) => group.group_uuid === e.target.value)
                    if (target) run(() => setGroupMembers(target.group_uuid as string, idsWithMember(target, student.user_id), token))
                  }}
                  className="h-8 rounded-lg bg-white px-2 text-xs ring-1 ring-inset ring-neutral-200"
                >
                  <option value="" disabled>{t('assessment.groups.choose_group', 'Choose a group')}</option>
                  {teams.map((group) => (
                    <option key={group.group_uuid} value={group.group_uuid as string}>{group.name}</option>
                  ))}
                </select>
              </li>
            ))}
          </ul>
        )}
      </SectionCard>
    </>
  )
}
