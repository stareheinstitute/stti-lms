'use client'
import React, { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { BTN_SECONDARY, BTN_SECONDARY_SM, Chip, INPUT, SectionCard } from '@components/Dashboard/Shared/DashKit/DashKit'
import { ClassDetail } from '@services/classes/classes'
import {
  ClassSession,
  addDaysOff,
  addRule,
  addSession,
  availableProviders,
  changeSession,
  getTimetable,
  removeDaysOff,
  removeRule,
} from '@services/classes/sessions'
import SessionMeeting from './SessionMeeting'
import { formatInZone, zonedToUtcIso } from './zonedTime'
import { useClassApi } from './useClassApi'

const WEEKDAYS = [0, 1, 2, 3, 4, 5, 6]

/** A class's weekly slots, days it does or does not meet, and the sessions they produce. */
export default function ClassTimetable({ klass }: { klass: ClassDetail }) {
  const { t, i18n } = useTranslation()
  const { token, orgId, busy, change, ready } = useClassApi()
  const { data } = useQuery({
    queryKey: ['classes-area', 'timetable', klass.class_uuid],
    queryFn: () => getTimetable(klass.class_uuid, token),
    enabled: ready,
  })
  const { data: providerList } = useQuery({
    queryKey: ['classes-area', 'providers', orgId],
    queryFn: () => availableProviders(orgId, token),
    enabled: ready,
  })
  const [slot, setSlot] = useState({ weekday: 0, starts_at: '09:00', duration_minutes: 60 })
  const [day, setDay] = useState({ name: '', starts_on: '', ends_on: '', kind: 'holiday' as 'holiday' | 'open' })
  const [extra, setExtra] = useState({ date: '', from: '09:00', to: '10:00', title: '' })

  if (!data) return <div className="h-40 animate-pulse rounded-2xl bg-neutral-100" />
  if (!data.live_classes) return <p className="text-sm text-neutral-500">{t('classes_area.timetable.live_off')}</p>

  const zone = data.timezone
  const providers = providerList?.providers ?? []
  const weekdayName = (weekday: number) =>
    new Intl.DateTimeFormat(i18n.language, { weekday: 'long' }).format(new Date(Date.UTC(2024, 0, 1 + weekday)))

  const submitSlot = (event: React.FormEvent) => {
    event.preventDefault()
    change(() => addRule(klass.class_uuid, slot, token))
  }
  const submitDay = async (event: React.FormEvent) => {
    event.preventDefault()
    const done = await change(() =>
      addDaysOff(
        { org_id: orgId, scope: 'class', scope_key: klass.class_uuid, kind: day.kind, name: day.name, starts_on: day.starts_on, ends_on: day.ends_on || day.starts_on },
        token,
      ),
    )
    if (done !== undefined) setDay({ name: '', starts_on: '', ends_on: '', kind: 'holiday' })
  }
  const submitExtra = async (event: React.FormEvent) => {
    event.preventDefault()
    const done = await change(() =>
      addSession(
        klass.class_uuid,
        { starts_at: zonedToUtcIso(extra.date, extra.from, zone), ends_at: zonedToUtcIso(extra.date, extra.to, zone), title: extra.title || undefined },
        token,
      ),
    )
    if (done !== undefined) setExtra({ date: '', from: '09:00', to: '10:00', title: '' })
  }

  return (
    <>
      <SectionCard title={t('classes_area.timetable.weekly')} description={t('classes_area.timetable.zone', { zone })}>
        <ul className="mb-3 divide-y divide-neutral-100">
          {data.rules.map((rule) => (
            <li key={rule.id} className="flex items-center gap-3 py-2 text-sm">
              <span className="flex-1">
                <span className="font-semibold">{weekdayName(rule.weekday)}</span> · {rule.starts_at} ·{' '}
                {t('classes_area.timetable.minutes', { count: rule.duration_minutes })}
              </span>
              <button type="button" disabled={busy} onClick={() => change(() => removeRule(klass.class_uuid, rule.id, token))} className={BTN_SECONDARY_SM}>
                {t('classes_area.remove')}
              </button>
            </li>
          ))}
        </ul>
        <form onSubmit={submitSlot} className="flex flex-wrap gap-2">
          <select className={INPUT} value={slot.weekday} onChange={(e) => setSlot({ ...slot, weekday: Number(e.target.value) })} aria-label={t('classes_area.timetable.weekday')}>
            {WEEKDAYS.map((weekday) => (
              <option key={weekday} value={weekday}>{weekdayName(weekday)}</option>
            ))}
          </select>
          <input type="time" required className={INPUT} value={slot.starts_at} onChange={(e) => setSlot({ ...slot, starts_at: e.target.value })} aria-label={t('classes_area.timetable.starts')} />
          <input type="number" min={1} max={1440} required className={INPUT} value={slot.duration_minutes} onChange={(e) => setSlot({ ...slot, duration_minutes: Number(e.target.value) })} aria-label={t('classes_area.timetable.duration')} />
          <button type="submit" disabled={busy} className={BTN_SECONDARY}>{t('classes_area.add')}</button>
        </form>
      </SectionCard>

      <SectionCard title={t('classes_area.timetable.days_off')} description={t('classes_area.timetable.days_off_hint')}>
        <ul className="mb-3 divide-y divide-neutral-100">
          {data.exceptions.map((row) => (
            <li key={row.id} className="flex items-center gap-3 py-2 text-sm">
              <span className="flex-1">
                <span className="font-semibold">{row.name}</span> · {row.starts_on}{row.ends_on !== row.starts_on ? ` → ${row.ends_on}` : ''}
              </span>
              <Chip tone={row.kind === 'open' ? 'emerald' : 'neutral'}>{t(`classes_area.timetable.kind_${row.kind}`)}</Chip>
              {row.scope === 'class' && (
                <button type="button" disabled={busy} onClick={() => change(() => removeDaysOff(row.id, token))} className={BTN_SECONDARY_SM}>
                  {t('classes_area.remove')}
                </button>
              )}
            </li>
          ))}
        </ul>
        <form onSubmit={submitDay} className="flex flex-wrap gap-2">
          <input required className={INPUT} value={day.name} onChange={(e) => setDay({ ...day, name: e.target.value })} placeholder={t('classes_area.timetable.day_name')} aria-label={t('classes_area.timetable.day_name')} />
          <input type="date" required className={INPUT} value={day.starts_on} onChange={(e) => setDay({ ...day, starts_on: e.target.value })} aria-label={t('classes_area.timetable.from')} />
          <input type="date" className={INPUT} value={day.ends_on} onChange={(e) => setDay({ ...day, ends_on: e.target.value })} aria-label={t('classes_area.timetable.to')} />
          <select className={INPUT} value={day.kind} onChange={(e) => setDay({ ...day, kind: e.target.value as 'holiday' | 'open' })} aria-label={t('classes_area.timetable.kind')}>
            <option value="holiday">{t('classes_area.timetable.kind_holiday')}</option>
            <option value="open">{t('classes_area.timetable.kind_open')}</option>
          </select>
          <button type="submit" disabled={busy} className={BTN_SECONDARY}>{t('classes_area.add')}</button>
        </form>
      </SectionCard>

      <SectionCard title={t('classes_area.timetable.sessions')}>
        <ul className="mb-3 divide-y divide-neutral-100">
          {data.sessions.map((session) => (
            <SessionRow key={session.session_uuid} session={session} zone={zone} klass={klass} providers={providers} />
          ))}
          {data.sessions.length === 0 && <li className="py-2 text-sm text-neutral-500">{t('classes_area.timetable.no_sessions')}</li>}
        </ul>
        <form onSubmit={submitExtra} className="flex flex-wrap gap-2">
          <input type="date" required className={INPUT} value={extra.date} onChange={(e) => setExtra({ ...extra, date: e.target.value })} aria-label={t('classes_area.timetable.from')} />
          <input type="time" required className={INPUT} value={extra.from} onChange={(e) => setExtra({ ...extra, from: e.target.value })} aria-label={t('classes_area.timetable.starts')} />
          <input type="time" required className={INPUT} value={extra.to} onChange={(e) => setExtra({ ...extra, to: e.target.value })} aria-label={t('classes_area.timetable.ends')} />
          <input className={INPUT} value={extra.title} onChange={(e) => setExtra({ ...extra, title: e.target.value })} placeholder={t('classes_area.timetable.session_title')} aria-label={t('classes_area.timetable.session_title')} />
          <button type="submit" disabled={busy} className={BTN_SECONDARY}>{t('classes_area.timetable.add_session')}</button>
        </form>
      </SectionCard>
    </>
  )
}

function SessionRow({ session, zone, klass, providers }: { session: ClassSession; zone: string; klass: ClassDetail; providers: ('google_meet' | 'zoom')[] }) {
  const { t, i18n } = useTranslation()
  const { token, busy, change } = useClassApi()
  const when = formatInZone(session.starts_at, zone, i18n.language)
  const cancelled = session.status === 'cancelled'
  return (
    <li className="py-2 text-sm">
      <div className="flex items-center gap-3">
        <span className={`flex-1 ${cancelled ? 'text-neutral-400 line-through' : ''}`}>
          <span className="font-semibold">{when.day}</span> · {when.time}
          {session.title ? ` · ${session.title}` : ''}
        </span>
        {cancelled && <Chip tone="rose">{t(`classes_area.timetable.cancelled_${session.cancel_reason ?? 'staff'}`)}</Chip>}
        {session.edited && !cancelled && <Chip tone="sky">{t('classes_area.timetable.edited')}</Chip>}
        <button
          type="button"
          disabled={busy}
          onClick={() => change(() => changeSession(klass.class_uuid, session.session_uuid, { cancelled: !cancelled }, token))}
          className={BTN_SECONDARY_SM}
        >
          {cancelled ? t('classes_area.timetable.restore') : t('classes_area.timetable.cancel')}
        </button>
      </div>
      <SessionMeeting classUuid={klass.class_uuid} session={session} providers={providers} />
    </li>
  )
}
