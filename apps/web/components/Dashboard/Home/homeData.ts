'use client'
import { useQuery } from '@tanstack/react-query'
import { queryKeys } from '@/lib/query/keys'
import { useOrg } from '@components/Contexts/OrgContext'
import { useLHSession } from '@components/Contexts/LHSessionContext'
import { getAPIUrl } from '@services/config/config'
import { apiFetch } from '@services/utils/ts/requests'
import { getAllOrgCourses } from '@services/courses/courses'
import { getLandingSite, landingQueryKeys } from '@services/landing/landing'
import { ROWS_PER_KIND } from '@/lib/dashboard/waitingWork'

// The home page reads courses, members and the website from more than one
// block. Each block calls these hooks so they share one request (and, for
// courses, the same cache entry the courses page uses, so opening it after
// home is instant).

function useHomeSession() {
  const org = useOrg() as any
  const session = useLHSession() as any
  return { orgId: org?.id as number | undefined, orgslug: org?.slug as string | undefined, token: session?.data?.tokens?.access_token as string | undefined }
}

export function useHomeCourses() {
  const { orgslug, token } = useHomeSession()
  return useQuery<any[]>({
    queryKey: queryKeys.courses.dashAll(orgslug!),
    queryFn: () => getAllOrgCourses(orgslug!, token),
    enabled: !!token && !!orgslug,
    staleTime: 60_000,
  })
}

type MemberPage = { items?: any[]; total?: number }

// Kept under the org users key, so every member change refreshes these.
function useMemberPage(query: string) {
  const { orgId, token } = useHomeSession()
  return useQuery<MemberPage>({
    queryKey: [...queryKeys.org.users(orgId!), 'home', query],
    queryFn: () => apiFetch(`${getAPIUrl()}orgs/${orgId}/users?page=1&${query}`, token),
    enabled: !!token && !!orgId,
    staleTime: 60_000,
  })
}

/** The newest members who have not verified their email, and how many there are. */
export const useUnverifiedMembers = () => useMemberPage(`limit=${ROWS_PER_KIND.member}&sort_order=desc&status=unverified`)

/** A one-row page: only the total is read. */
export const useMemberCount = () => useMemberPage('limit=1')

export function useHomeSite() {
  const { orgId, token } = useHomeSession()
  return useQuery({
    queryKey: landingQueryKeys.site(orgId!),
    queryFn: () => getLandingSite(orgId!, token!),
    enabled: !!orgId && !!token,
    staleTime: 60_000,
  })
}
