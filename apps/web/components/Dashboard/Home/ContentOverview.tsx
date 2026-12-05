'use client'
/** The size of the school at a glance: one thin strip of counts, each a way in. */
import React from 'react'
import Link from 'next/link'
import { useQuery } from '@tanstack/react-query'
import { queryKeys } from '@/lib/query/keys'
import { useTranslation } from 'react-i18next'
import { Panel, Skeleton } from '@/design'
import { useOrg } from '@components/Contexts/OrgContext'
import { useLHSession } from '@components/Contexts/LHSessionContext'
import { getCommunities } from '@services/communities/communities'
import { getOrgPodcasts } from '@services/podcasts/podcasts'
import { useHomeCourses, useMemberCount } from './homeData'

type Count = { key: string; label: string; value: number | null; hint?: string; href: string }

function useContentCounts(): Count[] {
  const { t } = useTranslation()
  const org = useOrg() as any
  const session = useLHSession() as any
  const token = session?.data?.tokens?.access_token
  const orgslug = org?.slug
  const orgId = org?.id
  const rf = org?.config?.config?.resolved_features
  const features = org?.config?.config?.features
  const isEnabled = (feature: string, defaultDisabled = false) => {
    if (rf?.[feature]) return rf[feature].enabled
    const v1 = features?.[feature]
    return defaultDisabled ? v1?.enabled === true : v1?.enabled !== false
  }

  const courses = useHomeCourses()
  const members = useMemberCount()
  const communitiesEnabled = isEnabled('communities')
  const communities = useQuery({
    queryKey: queryKeys.community.list(orgId),
    queryFn: () => getCommunities(orgId, 1, 500, null, token),
    enabled: !!communitiesEnabled && !!token && !!orgId,
    staleTime: 60_000,
  })
  const podcastsEnabled = isEnabled('podcasts', true)
  const podcasts = useQuery({
    queryKey: [...queryKeys.podcasts.list(orgslug), 'overview'],
    queryFn: () => getOrgPodcasts(orgslug, null, token, true),
    enabled: !!podcastsEnabled && !!token && !!orgslug,
    staleTime: 60_000,
  })

  const published = (courses.data ?? []).filter((c: any) => c.published).length
  const counts: (Count | false)[] = [
    {
      key: 'courses',
      label: t('dashboard.home.courses'),
      value: courses.data ? courses.data.length : null,
      hint: courses.data ? `${published} ${t('dashboard.home.published')}` : undefined,
      href: '/dash/courses',
    },
    { key: 'members', label: t('dashboard.home.members'), value: members.data ? members.data.total ?? 0 : null, href: '/dash/users/settings/users' },
    communitiesEnabled && {
      key: 'communities',
      label: t('dashboard.home.communities'),
      value: communities.data ? (communities.data as any[]).length : null,
      href: '/dash/communities',
    },
    podcastsEnabled && {
      key: 'podcasts',
      label: t('dashboard.home.podcasts'),
      value: podcasts.data ? (podcasts.data as any[]).length : null,
      href: '/dash/podcasts',
    },
  ]
  return counts.filter((c): c is Count => !!c)
}

export default function ContentOverview() {
  const counts = useContentCounts()
  return (
    // The 1px gaps over a grey fill draw the dividers, however the cells wrap.
    <Panel as="ul" className="flex flex-wrap gap-px overflow-hidden !bg-neutral-100">
      {counts.map((count) => (
        <li key={count.key} className="flex-1 basis-[45%] bg-white sm:basis-0">
          <Link
            href={count.href}
            className="flex h-full flex-wrap items-baseline gap-x-2 px-5 py-3.5 transition-colors hover:bg-neutral-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-neutral-900/20"
          >
            {count.value === null ? (
              <Skeleton className="h-6 w-8 self-center" />
            ) : (
              <span className="text-2xl font-semibold tabular-nums tracking-tight text-neutral-900">{count.value}</span>
            )}
            <span className="text-sm text-neutral-600">{count.label}</span>
            {count.hint && <span className="basis-full text-xs text-neutral-500">{count.hint}</span>}
          </Link>
        </li>
      ))}
    </Panel>
  )
}
