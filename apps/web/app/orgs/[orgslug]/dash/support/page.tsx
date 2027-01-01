'use client'
import React, { Suspense, useState } from 'react'
import { useSearchParams } from 'next/navigation'
import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { Lifebuoy } from '@/lib/icons'
import { DashPage, DashPageHeader } from '@/design'
import { Chip, EmptyState, SegmentedControl } from '@components/Dashboard/Shared/DashKit/DashKit'
import { useClassApi } from '@components/Dashboard/Classes/useClassApi'
import TicketThread, { STATUS_TONE } from '@components/Support/TicketThread'
import { TicketStatus, getQueue } from '@services/support/support'

type Filter = TicketStatus | ''

function SupportQueue() {
  const { t } = useTranslation()
  const { orgId, token, ready } = useClassApi()
  const fromLink = useSearchParams().get('ticket')
  const [status, setStatus] = useState<Filter>('open')
  const [picked, setPicked] = useState<string | null>(fromLink)
  const { data, error } = useQuery({ queryKey: ['support', 'queue', orgId, status], queryFn: () => getQueue(orgId, status, token), enabled: ready, retry: false })
  const tickets = data?.tickets ?? []

  return (
    <DashPage bottom="xl">
      <DashPageHeader
        breadcrumbs={[{ label: t('support.queue.title', 'Support'), href: '/dash/support', icon: <Lifebuoy size={14} /> }]}
        title={t('support.queue.title', 'Support')}
        subtitle={t('support.queue.subtitle', 'Questions from students. Waiting tickets are listed first.')}
      />
      <div className="mt-4"><SegmentedControl<Filter> value={status} onChange={setStatus} options={[
        { key: 'open', label: t('support.status.open', 'Open') }, { key: 'answered', label: t('support.status.answered', 'Answered') },
        { key: 'closed', label: t('support.status.closed', 'Closed') }, { key: '', label: t('support.queue.all', 'All') },
      ]} /></div>
      {error ? <p className="mt-6 text-sm text-rose-600">{t('support.queue.forbidden', 'Only administrators can see the support queue.')}</p> : (
        <div className="mt-4 grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,2fr)]">
          <div>
            {data && tickets.length === 0 ? (
              <EmptyState icon={<Lifebuoy size={20} />} title={t('support.queue.empty', 'No tickets here')} />
            ) : (
              <ul className="divide-y divide-neutral-100 rounded-2xl border border-neutral-200 bg-white" data-testid="support-queue">
                {tickets.map((ticket) => (
                  <li key={ticket.ticket_uuid}>
                    <button type="button" onClick={() => setPicked(ticket.ticket_uuid)} aria-current={picked === ticket.ticket_uuid} className={`flex w-full flex-col gap-1 px-4 py-3 text-start hover:bg-neutral-50 ${picked === ticket.ticket_uuid ? 'bg-neutral-50' : ''}`}>
                      <span className="truncate text-sm font-medium text-neutral-900" dir="auto">{ticket.subject}</span>
                      <span className="flex items-center justify-between gap-2 text-xs text-neutral-500"><span dir="auto">{ticket.student}</span><Chip tone={STATUS_TONE[ticket.status]}>{t(`support.status.${ticket.status}`, ticket.status)}</Chip></span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
          <div>{picked ? <TicketThread ticketUuid={picked} /> : <p className="text-sm text-neutral-500">{t('support.queue.pick', 'Pick a ticket to read and answer it.')}</p>}</div>
        </div>
      )}
    </DashPage>
  )
}

export default function SupportQueuePage() {
  return <Suspense><SupportQueue /></Suspense>
}
