'use client'

import { useQuery } from '@tanstack/react-query'
import { useLHSession } from '@components/Contexts/LHSessionContext'
import { queryKeys } from '@/lib/query/keys'
import { getRequiredWork } from '@services/assessment/requiredWork'
import type { RequiredWorkSummary } from '@/lib/assessment/requirements'

/**
 * The signed-in learner's required exercises for one course: what they still
 * have to hand in, what that holds back, and their course result so far.
 * `null` for visitors and for courses that ask for nothing.
 */
export function useRequiredWork(courseUuid: string | undefined) {
  const session = useLHSession() as any
  const accessToken = session?.data?.tokens?.access_token
  const { data } = useQuery({
    queryKey: queryKeys.assessment.requiredWork(courseUuid || ''),
    queryFn: async (): Promise<RequiredWorkSummary | null> => {
      const res = await getRequiredWork(`course_${String(courseUuid).replace(/^course_/, '')}`, accessToken)
      return res.success ? res.data : null
    },
    enabled: !!courseUuid && !!accessToken,
    staleTime: 30_000,
  })
  return data ?? null
}
