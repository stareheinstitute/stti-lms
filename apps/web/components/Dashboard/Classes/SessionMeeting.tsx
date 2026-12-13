'use client'
import React, { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import toast from 'react-hot-toast'
import { BTN_SECONDARY_SM, Chip, INPUT } from '@components/Dashboard/Shared/DashKit/DashKit'
import {
  ClassSession,
  MeetingProviderName,
  getSessionLink,
  requestMeeting,
  setSessionLink,
} from '@services/classes/sessions'
import { useClassApi } from './useClassApi'

/**
 * The meeting side of one session: the link people will use, and how staff
 * attach one — by pasting it, or by asking Google Meet or Zoom for a meeting.
 * Created meetings arrive a moment later, so a pending one is polled.
 */
export default function SessionMeeting({
  classUuid,
  session,
  providers,
}: {
  classUuid: string
  session: ClassSession
  providers: MeetingProviderName[]
}) {
  const { t } = useTranslation()
  const { token, busy, change, ready } = useClassApi()
  const [pasting, setPasting] = useState(false)
  const [pasted, setPasted] = useState('')
  const [unusualHost, setUnusualHost] = useState(false)

  const { data: link } = useQuery({
    queryKey: ['classes-area', 'session-link', session.session_uuid, session.has_link],
    queryFn: () => getSessionLink(classUuid, session.session_uuid, token),
    enabled: ready && session.status === 'scheduled',
    refetchInterval: (query) => (query.state.data?.state === 'pending' ? 5000 : false),
  })

  const save = async (event: React.FormEvent) => {
    event.preventDefault()
    const done = await change(() =>
      setSessionLink(classUuid, session.session_uuid, { join_url: pasted.trim(), confirmed_host: unusualHost }, token),
    )
    if (done !== undefined) {
      setPasting(false)
      setPasted('')
    }
  }

  const ask = async (provider: MeetingProviderName) => {
    const result = await change(() => requestMeeting(classUuid, session.session_uuid, provider, token))
    result?.overlaps.forEach((warning) => toast(warning, { icon: '⚠️' }))
  }

  if (session.status === 'cancelled') return null

  return (
    <div className="mt-2 flex flex-wrap items-center gap-2 text-xs">
      {link?.state === 'pending' && <Chip tone="amber">{t('classes_area.timetable.meeting_pending')}</Chip>}
      {link?.state === 'failed' && <Chip tone="rose">{t('classes_area.timetable.meeting_failed')}</Chip>}
      {link?.join_url && (
        <a href={link.join_url} target="_blank" rel="noopener noreferrer" className="font-semibold text-sky-700 underline">
          {t('classes_area.timetable.join')}
        </a>
      )}
      {link?.host_url && (
        <a href={link.host_url} target="_blank" rel="noopener noreferrer" className="text-neutral-600 underline">
          {t('classes_area.timetable.host_link')}
        </a>
      )}
      <button type="button" disabled={busy} onClick={() => setPasting((open) => !open)} className={BTN_SECONDARY_SM}>
        {t('classes_area.timetable.paste_link')}
      </button>
      {providers.map((provider) => (
        <button key={provider} type="button" disabled={busy} onClick={() => ask(provider)} className={BTN_SECONDARY_SM}>
          {t(`classes_area.timetable.create_${provider}`)}
        </button>
      ))}
      {link?.join_url && (
        <button
          type="button"
          disabled={busy}
          onClick={() => change(() => setSessionLink(classUuid, session.session_uuid, { join_url: null }, token))}
          className={BTN_SECONDARY_SM}
        >
          {t('classes_area.timetable.clear_link')}
        </button>
      )}
      {pasting && (
        <form onSubmit={save} className="flex w-full flex-wrap items-center gap-2">
          <input
            type="url"
            required
            className={`${INPUT} min-w-0 flex-1`}
            value={pasted}
            onChange={(e) => setPasted(e.target.value)}
            placeholder="https://meet.google.com/…"
            aria-label={t('classes_area.timetable.paste_link')}
          />
          <label className="flex items-center gap-1.5 text-neutral-600">
            <input type="checkbox" checked={unusualHost} onChange={(e) => setUnusualHost(e.target.checked)} />
            {t('classes_area.timetable.unusual_host')}
          </label>
          <button type="submit" disabled={busy} className={BTN_SECONDARY_SM}>
            {t('classes_area.save')}
          </button>
        </form>
      )}
    </div>
  )
}
