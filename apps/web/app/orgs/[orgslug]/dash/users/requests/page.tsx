'use client'
import React, { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import toast from 'react-hot-toast'
import {
  BTN_PRIMARY,
  BTN_SECONDARY,
  Chip,
  DashPageHeader,
  EmptyState,
  INPUT,
  SectionCard,
} from '@components/Dashboard/Shared/DashKit/DashKit'
import { useClassApi } from '@components/Dashboard/Classes/useClassApi'
import { UserPlus } from '@/lib/icons'
import {
  ClassSummary,
  JoinRequest,
  approveJoinRequest,
  listClasses,
  listJoinRequests,
  rejectJoinRequest,
} from '@services/classes/classes'

/** People waiting for an administrator to let them into the institute. */
export default function JoinRequestsPage() {
  const { t } = useTranslation()
  const { orgId, token, ready } = useClassApi()
  const { data: requests, error } = useQuery({
    queryKey: ['classes-area', 'join-requests', orgId],
    queryFn: () => listJoinRequests(orgId, 'pending', token),
    enabled: ready,
  })
  const { data: classes } = useQuery({
    queryKey: ['classes-area', 'classes', orgId],
    queryFn: () => listClasses(orgId, token),
    enabled: ready,
  })
  const openClasses = classes?.filter((c) => c.status === 'open' || c.status === 'running') ?? []

  return (
    <div className="flex w-full min-w-0 flex-col gap-5 px-4 pb-10 sm:px-10">
      <DashPageHeader
        breadcrumbs={[
          { label: t('common.users'), href: '/dash/users/settings/users' },
          { label: t('classes_area.requests.title'), href: '/dash/users/requests' },
        ]}
        title={t('classes_area.requests.title')}
        subtitle={t('classes_area.requests.subtitle')}
      />
      {error && <p className="text-sm text-neutral-500">{t('classes_area.requests.admins_only')}</p>}
      {requests?.length === 0 && <EmptyState icon={<UserPlus size={22} />} title={t('classes_area.requests.empty')} />}
      {requests?.map((request) => (
        <RequestCard key={request.id} request={request} classes={openClasses} />
      ))}
    </div>
  )
}

function RequestCard({ request, classes }: { request: JoinRequest; classes: ClassSummary[] }) {
  const { t } = useTranslation()
  const { token, busy, change } = useClassApi()
  const [classUuid, setClassUuid] = useState('')
  const [reason, setReason] = useState('')

  const approve = async () => {
    const outcome = await change(() => approveJoinRequest(request.id, classUuid || null, token))
    // Approved into the institute even when the class refused them.
    if (outcome?.class_error) toast.error(outcome.class_error)
  }

  return (
    <SectionCard title={request.name} description={request.email}>
      <div className="flex flex-col gap-3">
        {!request.email_verified && <div><Chip tone="amber">{t('classes_area.requests.unverified')}</Chip></div>}
        <div className="flex flex-wrap gap-2">
          <select
            className={`${INPUT} max-w-xs`}
            value={classUuid}
            onChange={(e) => setClassUuid(e.target.value)}
            aria-label={t('classes_area.requests.into_class')}
          >
            <option value="">{t('classes_area.requests.no_class')}</option>
            {classes.map((c) => (
              <option key={c.class_uuid} value={c.class_uuid}>{c.name}</option>
            ))}
          </select>
          <button type="button" disabled={busy} onClick={approve} className={BTN_PRIMARY}>
            {t('classes_area.requests.approve')}
          </button>
        </div>
        <div className="flex flex-wrap gap-2">
          <input
            className={`${INPUT} max-w-xs`}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            placeholder={t('classes_area.requests.reason')}
            aria-label={t('classes_area.requests.reason')}
          />
          <button
            type="button"
            disabled={busy}
            onClick={() => change(() => rejectJoinRequest(request.id, reason, token))}
            className={BTN_SECONDARY}
          >
            {t('classes_area.requests.reject')}
          </button>
        </div>
      </div>
    </SectionCard>
  )
}
