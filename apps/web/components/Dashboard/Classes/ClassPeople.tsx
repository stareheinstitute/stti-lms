'use client'
import React, { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import toast from 'react-hot-toast'
import { BTN_SECONDARY, BTN_SECONDARY_SM, INPUT, SectionCard } from '@components/Dashboard/Shared/DashKit/DashKit'
import useAdminStatus from '@components/Hooks/useAdminStatus'
import { ClassDetail, addClassStaff, createJoinCode, listJoinCodes, removeClassStaff } from '@services/classes/classes'
import { useClassApi } from './useClassApi'

/** Who teaches the class, and the codes students can join it with. */
export default function ClassPeople({ klass }: { klass: ClassDetail }) {
  const { t } = useTranslation()
  const { token, busy, change } = useClassApi()
  const { isAdmin } = useAdminStatus()
  const [email, setEmail] = useState('')

  const add = async (event: React.FormEvent) => {
    event.preventDefault()
    if ((await change(() => addClassStaff(klass.class_uuid, email, token))) !== undefined) setEmail('')
  }

  return (
    <>
      <SectionCard title={t('classes_area.people.staff')}>
        <ul className="mb-3 divide-y divide-neutral-100">
          {klass.staff.map((person) => (
            <li key={person.id} className="flex items-center gap-3 py-2 text-sm">
              <span className="min-w-0 flex-1 truncate">
                <span className="font-semibold text-neutral-900">{person.name}</span>{' '}
                <span className="text-neutral-500">{person.email}</span>
              </span>
              <button
                type="button"
                disabled={busy}
                onClick={() => change(() => removeClassStaff(klass.class_uuid, person.id, token))}
                className={BTN_SECONDARY_SM}
              >
                {t('classes_area.remove')}
              </button>
            </li>
          ))}
        </ul>
        <form onSubmit={add} className="flex gap-2">
          <input type="email" required className={INPUT} value={email} onChange={(e) => setEmail(e.target.value)} placeholder={t('classes_area.people.staff_email')} aria-label={t('classes_area.people.staff_email')} />
          <button type="submit" disabled={busy} className={`${BTN_SECONDARY} shrink-0`}>{t('classes_area.add')}</button>
        </form>
      </SectionCard>
      {isAdmin && klass.usergroup_id && <JoinCodes usergroupId={klass.usergroup_id} />}
    </>
  )
}

function JoinCodes({ usergroupId }: { usergroupId: number }) {
  const { t } = useTranslation()
  const { token, busy, change, ready } = useClassApi()
  const { data } = useQuery({
    queryKey: ['classes-area', 'codes', usergroupId],
    queryFn: () => listJoinCodes(usergroupId, token),
    enabled: ready,
  })
  const active = data?.items.filter((c) => c.status === 'active') ?? []

  const copy = async (code: string) => {
    await navigator.clipboard.writeText(code)
    toast.success(t('classes_area.people.copied'))
  }

  return (
    <SectionCard title={t('classes_area.people.codes')} description={t('classes_area.people.codes_hint')}>
      <ul className="mb-3 space-y-2">
        {active.map((c) => (
          <li key={c.id} className="flex items-center gap-3 text-sm">
            <code className="font-semibold tracking-wider text-neutral-900">{c.code}</code>
            <button type="button" onClick={() => copy(c.code)} className={BTN_SECONDARY_SM}>{t('classes_area.people.copy')}</button>
          </li>
        ))}
      </ul>
      <button type="button" disabled={busy} onClick={() => change(() => createJoinCode(usergroupId, token))} className={BTN_SECONDARY}>
        {t('classes_area.people.new_code')}
      </button>
    </SectionCard>
  )
}
