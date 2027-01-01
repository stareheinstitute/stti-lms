'use client'
import React, { useState } from 'react'
import Link from 'next/link'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import toast from 'react-hot-toast'
import { BTN_PRIMARY, Chip, INPUT, TEXTAREA } from '@components/Dashboard/Shared/DashKit/DashKit'
import { useClassApi } from '@components/Dashboard/Classes/useClassApi'
import { STATUS_TONE } from '@components/Support/TicketThread'
import { MAX_BODY_CHARACTERS, MAX_SUBJECT_CHARACTERS, getMyTickets, openTicket } from '@services/support/support'
import { getErrorMessage } from '@services/utils/ts/errorMessage'
import { getUriWithOrg } from '@services/config/config'

/** Help: raise a ticket to the administrators and follow the ones already raised. */
export default function SupportPage() {
  const { t } = useTranslation()
  const { org, orgId, token, ready } = useClassApi()
  const queryClient = useQueryClient()
  const [subject, setSubject] = useState('')
  const [body, setBody] = useState('')
  const [busy, setBusy] = useState(false)
  const { data } = useQuery({ queryKey: ['support', 'mine', orgId], queryFn: () => getMyTickets(orgId, token), enabled: ready })

  const submit = async (event: React.FormEvent) => {
    event.preventDefault()
    setBusy(true)
    try {
      await openTicket(orgId, subject.trim(), body.trim(), token)
      setSubject('')
      setBody('')
      toast.success(t('support.raised', 'Sent. An administrator will reply here.'))
      await queryClient.invalidateQueries({ queryKey: ['support'] })
    } catch (failure) {
      toast.error(getErrorMessage((failure as any)?.detail, t('classes_area.error')))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-6 px-4 py-8">
      <h1 className="text-2xl font-bold text-neutral-900">{t('support.title', 'Help and support')}</h1>
      <form onSubmit={submit} className="flex flex-col gap-3 rounded-2xl border border-neutral-200 bg-white p-5">
        <h2 className="text-base font-semibold text-neutral-900">{t('support.new', 'Ask for help')}</h2>
        <input className={INPUT} value={subject} maxLength={MAX_SUBJECT_CHARACTERS} onChange={(e) => setSubject(e.target.value)} placeholder={t('support.subject', 'What is it about?')} aria-label={t('support.subject', 'What is it about?')} />
        <textarea className={TEXTAREA} rows={5} value={body} maxLength={MAX_BODY_CHARACTERS} onChange={(e) => setBody(e.target.value)} placeholder={t('support.message', 'Tell us what happened and what you expected.')} aria-label={t('support.message', 'Tell us what happened and what you expected.')} />
        <div><button type="submit" className={BTN_PRIMARY} disabled={busy || subject.trim().length < 3 || body.trim().length < 5}>{t('support.send_ticket', 'Send')}</button></div>
      </form>
      <section aria-label={t('support.mine', 'My tickets')} className="flex flex-col gap-2">
        <h2 className="text-base font-semibold text-neutral-900">{t('support.mine', 'My tickets')}</h2>
        {data && data.length === 0 && <p className="text-sm text-neutral-500">{t('support.none', 'You have not raised a ticket.')}</p>}
        <ul className="divide-y divide-neutral-100 rounded-2xl border border-neutral-200 bg-white">
          {(data ?? []).map((ticket) => (
            <li key={ticket.ticket_uuid}>
              <Link href={getUriWithOrg(org?.slug, `/support/${ticket.ticket_uuid}`)} className="flex items-center justify-between gap-3 px-4 py-3 hover:bg-neutral-50">
                <span className="min-w-0 truncate text-sm font-medium text-neutral-900" dir="auto">{ticket.subject}</span>
                <Chip tone={STATUS_TONE[ticket.status]}>{t(`support.status.${ticket.status}`, ticket.status)}</Chip>
              </Link>
            </li>
          ))}
        </ul>
      </section>
    </div>
  )
}
