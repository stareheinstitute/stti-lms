'use client'
import React, { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import toast from 'react-hot-toast'
import { BTN_PRIMARY, BTN_SECONDARY_SM, Chip, ChipTone, TEXTAREA } from '@components/Dashboard/Shared/DashKit/DashKit'
import { useClassApi } from '@components/Dashboard/Classes/useClassApi'
import { MAX_BODY_CHARACTERS, TicketStatus, closeTicket, getTicket, replyToTicket } from '@services/support/support'
import { getErrorMessage } from '@services/utils/ts/errorMessage'

export const STATUS_TONE: Record<TicketStatus, ChipTone> = { open: 'amber', answered: 'emerald', closed: 'neutral' }

/**
 * One ticket: its messages, a reply box and a close button. Message text is
 * always rendered as text (React escapes it); nothing here sets HTML. Replying to
 * a closed ticket reopens it.
 */
export default function TicketThread({ ticketUuid }: { ticketUuid: string }) {
  const { t, i18n } = useTranslation()
  const { token, ready } = useClassApi()
  const queryClient = useQueryClient()
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const { data, error } = useQuery({ queryKey: ['support', 'ticket', ticketUuid], queryFn: () => getTicket(ticketUuid, token), enabled: ready, retry: false })

  const act = async (work: () => Promise<unknown>) => {
    setBusy(true)
    try {
      await work()
      setText('')
      await queryClient.invalidateQueries({ queryKey: ['support'] })
    } catch (failure) {
      toast.error(getErrorMessage((failure as any)?.detail, t('classes_area.error')))
    } finally {
      setBusy(false)
    }
  }

  if (error) return <p className="text-sm text-rose-600">{t('support.private', 'This ticket is private to the person who raised it and the administrators.')}</p>
  if (!data) return <div className="h-32 animate-pulse rounded-2xl bg-neutral-100" />
  return (
    <section className="flex flex-col gap-4" data-testid="ticket-thread">
      <header className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-lg font-semibold text-neutral-900" dir="auto">{data.subject}</h2>
        <span className="flex items-center gap-2">
          <Chip tone={STATUS_TONE[data.status]}>{t(`support.status.${data.status}`, data.status)}</Chip>
          {data.status !== 'closed' && (
            <button type="button" className={BTN_SECONDARY_SM} disabled={busy} onClick={() => act(() => closeTicket(ticketUuid, token))}>{t('support.close', 'Close ticket')}</button>
          )}
        </span>
      </header>
      <ol className="flex flex-col gap-3">
        {data.messages.map((message, index) => (
          <li key={index} className={`rounded-2xl border p-4 ${message.from_staff ? 'border-emerald-200 bg-emerald-50' : 'border-neutral-200 bg-white'}`}>
            <p className="text-xs text-neutral-500">
              <span className="font-semibold text-neutral-700" dir="auto">{message.author}</span>
              {message.from_staff && <span className="ms-1">· {t('support.staff', 'Administrator')}</span>}
              <time className="ms-2" dateTime={message.at}>{new Date(message.at).toLocaleString(i18n.language)}</time>
            </p>
            <p className="mt-1 whitespace-pre-wrap break-words text-sm text-neutral-900" dir="auto">{message.body}</p>
          </li>
        ))}
      </ol>
      <div className="flex flex-col gap-2">
        <textarea
          className={TEXTAREA} rows={3} maxLength={MAX_BODY_CHARACTERS} value={text} onChange={(e) => setText(e.target.value)}
          aria-label={t('support.reply', 'Your reply')} placeholder={data.status === 'closed' ? t('support.reply_reopens', 'Replying reopens this ticket') : t('support.reply', 'Your reply')}
        />
        <div><button type="button" className={BTN_PRIMARY} disabled={busy || text.trim().length < 5} onClick={() => act(() => replyToTicket(ticketUuid, text.trim(), token))}>{t('support.send', 'Send reply')}</button></div>
      </div>
    </section>
  )
}
