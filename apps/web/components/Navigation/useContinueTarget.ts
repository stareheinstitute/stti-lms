'use client'
import { useMemo } from 'react'
import { useOrg } from '@components/Contexts/OrgContext'
import { useTrail } from '@/hooks/queries/useTrail'
import { summarizeRuns } from '@components/Pages/Trail/trailStats'
import { useNextActivities } from '@components/Pages/Trail/useNextActivity'
import { getUriWithOrg } from '@services/config/config'
import { courseToContinue } from '@/lib/navigation/continueTarget'

/** Where "Continue" leads for the signed-in learner, or null when there is nowhere to go. */
export function useContinueTarget(orgslug: string): { href: string; courseName: string } | null {
  const org = useOrg() as any
  const { data: trail } = useTrail(org?.id)
  const course = useMemo(() => courseToContinue(summarizeRuns(trail)), [trail])
  const next = useNextActivities(course ? [course] : [])
  const activity = course ? next[course.courseUuid] : null
  if (!course || !activity) return null
  return {
    href: getUriWithOrg(orgslug, `/course/${course.courseUuid.replace('course_', '')}/activity/${activity.activityId}`),
    courseName: course.course.name,
  }
}
