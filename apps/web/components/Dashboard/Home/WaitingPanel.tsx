'use client'
/**
 * The dashboard's main block: one list of everything waiting for a staff
 * member, each row with the one action that moves it on. A cleared row folds
 * out of the list.
 */
import React, { useState } from 'react'
import Link from 'next/link'
import { useTranslation } from 'react-i18next'
import { AnimatePresence, motion, useReducedMotion } from 'motion/react'
import { Check, CheckCircle, Globe, PencilSimple, UserFocus } from '@/lib/icons'
import { Button, Chip, Panel, buttonClass, formatRelative } from '@/design'
import { useOrg } from '@components/Contexts/OrgContext'
import { useNotificationFeed } from '@components/Notifications/useNotificationFeed'
import { useBody, useHeadline } from '@components/Notifications/useHeadline'
import { typeLook } from '@components/Notifications/look'
import { getUriWithOrg } from '@services/config/config'
import type { NotificationItem } from '@services/notifications/notifications'
import { firstOfEachKind, waitingWork, type WaitingRow } from '@/lib/dashboard/waitingWork'
import { useHomeCourses, useHomeSite, useUnverifiedMembers } from './homeData'
import { CardLink, ListSkeleton } from './homeKit'

const P = 'dashboard.home.waiting'
const MEMBERS_HREF = '/dash/users/settings/users'

function useWaitingWork() {
  const feed = useNotificationFeed({ audience: 'admin', unreadOnly: true, limit: 30 })
  const courses = useHomeCourses()
  const members = useUnverifiedMembers()
  const site = useHomeSite()
  const work = waitingWork({
    notifications: feed.items,
    unverified: { items: members.data?.items ?? [], total: members.data?.total ?? 0 },
    homePage: site.data?.pages.find((p) => p.is_home) ?? null,
    courses: courses.data ?? [],
  })
  return {
    ...work,
    isLoading: feed.isLoading || courses.isLoading || members.isLoading || site.isLoading,
    isError: feed.isError || courses.isError || members.isError,
    /** Notifications beyond the loaded page make the total a lower bound. */
    hasMore: feed.hasMore,
    retry: () => [feed, courses, members, site].forEach((q) => q.refetch()),
    clear: (uuid: string) => feed.act('read', [uuid]),
  }
}

export default function WaitingPanel() {
  const { t } = useTranslation()
  const still = useReducedMotion()
  const work = useWaitingWork()
  const [expanded, setExpanded] = useState(false)
  const short = firstOfEachKind(work.rows)
  const rows = expanded ? work.rows : short
  const empty = !work.isLoading && !work.isError && work.total === 0

  return (
    <Panel as="section" className="overflow-hidden" aria-labelledby="waiting-title" data-testid="home-waiting">
      <div className="flex items-center justify-between gap-3 border-b border-neutral-100 px-5 py-4">
        <h2 id="waiting-title" className="flex min-w-0 items-center gap-2 text-lg font-semibold tracking-tight text-neutral-900">
          <span className="truncate">{t(`${P}.title`)}</span>
          {!work.isLoading && work.total > 0 && (
            <Chip className="tabular-nums">
              {work.total}
              {work.hasMore ? '+' : ''}
            </Chip>
          )}
        </h2>
        <CardLink href="/dash/notifications">{t(`${P}.all_notifications`)}</CardLink>
      </div>

      {work.isError && (
        <div role="alert" className="flex flex-wrap items-center justify-between gap-3 border-b border-neutral-100 px-5 py-3">
          <p className="text-sm text-rose-700">{t(`${P}.load_error`)}</p>
          <Button size="sm" onClick={work.retry}>{t('common.retry')}</Button>
        </div>
      )}

      {work.isLoading ? (
        <ListSkeleton rows={4} />
      ) : empty ? (
        <div className="flex flex-col items-center gap-2 px-6 py-14 text-center">
          <CheckCircle size={34} className="text-emerald-600" />
          <p className="text-base font-semibold text-neutral-900">{t(`${P}.empty_title`)}</p>
          <p className="max-w-sm text-sm text-neutral-500">{t(`${P}.empty_text`)}</p>
        </div>
      ) : (
        <ul className="divide-y divide-neutral-100">
          <AnimatePresence initial={false}>
            {rows.map((row) => (
              <motion.li
                key={row.key}
                data-kind={row.kind}
                className="overflow-hidden"
                exit={{ opacity: 0, height: 0 }}
                transition={{ duration: still ? 0 : 0.24, ease: [0.23, 1, 0.32, 1] }}
              >
                <Row row={row} onClear={work.clear} />
              </motion.li>
            ))}
          </AnimatePresence>
        </ul>
      )}

      {!work.isLoading && (work.rows.length > short.length || work.unlistedMembers > 0) && (
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-neutral-100 px-3 py-2">
          {work.rows.length > short.length ? (
            <Button variant="ghost" size="sm" aria-expanded={expanded} onClick={() => setExpanded((v) => !v)}>
              {expanded ? t(`${P}.show_less`) : t(`${P}.show_all`, { total: work.rows.length })}
            </Button>
          ) : (
            <span />
          )}
          {work.unlistedMembers > 0 && (
            <Link href={MEMBERS_HREF} className={buttonClass('ghost', 'sm')}>
              {t(`${P}.more_members`, { count: work.unlistedMembers })}
            </Link>
          )}
        </div>
      )}
    </Panel>
  )
}

function Row({ row, onClear }: { row: WaitingRow; onClear: (_uuid: string) => void }) {
  const { t, i18n } = useTranslation()
  const meta = (...parts: (string | null | undefined)[]) => parts.filter(Boolean).join(' · ')

  if (row.kind === 'notification') return <NotificationWork item={row.item as NotificationItem} onClear={onClear} />
  if (row.kind === 'member') {
    const { user, joined_at } = row.member
    const name = `${user.first_name || ''} ${user.last_name || ''}`.trim() || user.username
    return (
      <WorkRow
        icon={<UserFocus size={20} />}
        title={name}
        detail={meta(t(`${P}.member_meta`), formatRelative(joined_at, i18n.language))}
        href={`${MEMBERS_HREF}?user=${user.id}&utab=security`}
        action={t(`${P}.verify`)}
      />
    )
  }
  if (row.kind === 'website') {
    return (
      <WorkRow
        icon={<Globe size={20} />}
        title={t(row.published ? `${P}.site_changes` : `${P}.site_unpublished`)}
        detail={t('website.title')}
        href="/dash/website"
        action={t(`${P}.review`)}
      />
    )
  }
  const id = row.course.course_uuid.replace('course_', '')
  return (
    <WorkRow
      icon={<PencilSimple size={20} />}
      title={row.course.name}
      detail={meta(t(`${P}.draft_meta`), formatRelative(row.course.update_date, i18n.language))}
      href={`/dash/courses/course/${id}/content`}
      action={t('dashboard.courses.home.edit')}
    />
  )
}

function NotificationWork({ item, onClear }: { item: NotificationItem; onClear: (_uuid: string) => void }) {
  const { t, i18n } = useTranslation()
  const org = useOrg() as any
  const headline = useHeadline(item)
  const body = useBody(item)
  const Icon = typeLook(item.type, item.category).Icon
  const clear = () => onClear(item.notification_uuid)
  return (
    <WorkRow
      icon={<Icon size={20} />}
      title={headline}
      detail={[body, formatRelative(item.created_at, i18n.language)].filter(Boolean).join(' · ')}
      important={item.important}
      href={item.path ? getUriWithOrg(org.slug, item.path) : null}
      action={t(`${P}.open`)}
      onFollow={clear}
      extra={
        <button
          type="button"
          onClick={clear}
          aria-label={`${t(`${P}.done`)}: ${headline}`}
          title={t(`${P}.done`)}
          className={buttonClass('ghost', 'icon')}
        >
          <Check size={16} />
        </button>
      }
    />
  )
}

function WorkRow({
  icon,
  title,
  detail,
  href,
  action,
  important,
  extra,
  onFollow,
}: {
  icon: React.ReactNode
  title: string
  detail: string
  href: string | null
  action: string
  important?: boolean
  extra?: React.ReactNode
  onFollow?: () => void
}) {
  const { t } = useTranslation()
  return (
    <div className="flex items-center gap-3 px-5 py-3.5 transition-colors hover:bg-neutral-50">
      <span className="shrink-0 text-neutral-500" aria-hidden>{icon}</span>
      <div className="min-w-0 flex-1">
        <p className="flex items-center gap-2">
          <span dir="auto" className="line-clamp-2 text-sm font-semibold text-neutral-900 sm:truncate sm:[display:block]">{title}</span>
          {important && <span role="img" aria-label={t('notifications.important')} className="size-2 shrink-0 rounded-full bg-amber-500" />}
        </p>
        <p dir="auto" className="mt-0.5 truncate text-xs text-neutral-500">{detail}</p>
      </div>
      <div className="flex shrink-0 items-center gap-1">
        {extra}
        {href && (
          <Link href={href} prefetch={false} onClick={onFollow} className={buttonClass('secondary', 'sm')} aria-label={`${action}: ${title}`}>
            {action}
          </Link>
        )}
      </div>
    </div>
  )
}
