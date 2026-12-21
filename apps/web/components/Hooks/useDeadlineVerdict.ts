'use client'

import { useQuery } from '@tanstack/react-query'
import { useLHSession } from '@components/Contexts/LHSessionContext'
import { getMyDeadline } from '@services/assessment/extensions'

export interface DeadlineVerdict {
  /** The server no longer accepts this learner's work (late work off, or too late). */
  closed: boolean
  /** Still accepted, but handed in now it costs `penaltyPercent` of the grade. */
  late: { penaltyPercent: number; lateMinutes: number } | null
  /** The moment the deadline falls for this learner (their extension counted), ISO. */
  deadline: string | null
}

/**
 * The learner's own deadline, as the server judges it: late work rules and any
 * extension included. Until the server has answered (or when it cannot be
 * reached) `fallbackClosed` -- the plain due-date check -- decides, so a
 * missing answer never opens a closed assignment's write paths wider than
 * before.
 */
export function useDeadlineVerdict(assignmentUuid: string | undefined, fallbackClosed: boolean): DeadlineVerdict {
  const session = useLHSession() as any
  const accessToken = session?.data?.tokens?.access_token
  const { data } = useQuery({
    queryKey: ['assessment', 'deadline', assignmentUuid],
    queryFn: async () => {
      const res = await getMyDeadline(assignmentUuid as string, accessToken)
      return res.success ? res.data : null
    },
    enabled: !!assignmentUuid && !!accessToken,
    staleTime: 30_000,
    refetchInterval: 60_000,
  })
  if (!data) return { closed: fallbackClosed, late: null, deadline: null }
  return {
    closed: data.state === 'closed',
    late: data.state === 'late' ? { penaltyPercent: data.penalty_percent, lateMinutes: data.late_minutes } : null,
    deadline: data.deadline,
  }
}
