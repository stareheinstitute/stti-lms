'use client'
import { useQueries, useQuery } from '@tanstack/react-query'
import { getAPIUrl } from '@services/config/config'
import { RequestBodyWithAuthHeader } from '@services/utils/ts/requests'
import { courseAssignmentsQuery } from '@/lib/query/dashQueries'
import { queryKeys } from '@/lib/query/keys'

export interface RecentItem {
  id: string
  href: string
  label: string
}

const SHOWN = 5

/**
 * The shortcuts under Courses and Assignments in the sidebar. Courses are read
 * on load; assignments only once their list has been asked for.
 */
export function useRecentTeaching(orgSlug: string | undefined, accessToken: string | undefined, wantAssignments: boolean) {
  const { data: courses } = useQuery({
    queryKey: [...queryKeys.courses.list(orgSlug || ''), 'recent', 8],
    queryFn: async () => {
      const url = `${getAPIUrl()}courses/org_slug/${orgSlug}/page/1/limit/8`
      const res = await fetch(url, RequestBodyWithAuthHeader('GET', null, null, accessToken))
      if (!res.ok) throw new Error('Failed to fetch courses')
      return res.json()
    },
    enabled: !!orgSlug,
    staleTime: 60_000,
  })
  const recent: any[] = Array.isArray(courses) ? courses.slice(0, SHOWN) : []

  // The assignments page's own cache entries: whichever asks first (this menu,
  // the page or its hover prefetch) serves the others.
  const assignmentLists = useQueries({
    queries: recent.map((course) => ({
      ...courseAssignmentsQuery(course.course_uuid, accessToken as string),
      enabled: wantAssignments && !!accessToken,
    })),
  })

  const recentCourses: RecentItem[] = recent.map((course) => ({
    id: course.course_uuid,
    href: `/dash/courses/course/${course.course_uuid.replace('course_', '')}/settings`,
    label: course.name,
  }))
  const recentAssignments: RecentItem[] = assignmentLists
    .flatMap((list: any) => list.data ?? [])
    .slice(0, SHOWN)
    .map((assignment: any) => ({
      id: assignment.assignment_uuid,
      href: `/dash/assignments/${assignment.assignment_uuid.replace('assignment_', '')}?subpage=editor`,
      label: assignment.title,
    }))

  return { recentCourses, recentAssignments }
}
