'use client'

import { useQuery } from '@tanstack/react-query'
import { useLHSession } from '@components/Contexts/LHSessionContext'
import { queryKeys } from '@/lib/query/keys'
import { getRequiredExercises, type RequiredExerciseSummary } from '@services/assessment/requiredWork'

/**
 * Staff view of which exercises in a course are required, keyed by activity.
 * The course tree leaves out activity details, so the editor asks here instead.
 * Empty for people who may not edit the course.
 */
export function useRequiredExercises(courseUuid: string | undefined) {
  const session = useLHSession() as any
  const accessToken = session?.data?.tokens?.access_token
  const { data } = useQuery({
    queryKey: queryKeys.assessment.requiredExercises(courseUuid || ''),
    queryFn: async (): Promise<RequiredExerciseSummary[]> => {
      const res = await getRequiredExercises(`course_${String(courseUuid).replace(/^course_/, '')}`, accessToken)
      return res.success && Array.isArray(res.data) ? res.data : []
    },
    enabled: !!courseUuid && !!accessToken,
    staleTime: 30_000,
  })
  return data ?? []
}
