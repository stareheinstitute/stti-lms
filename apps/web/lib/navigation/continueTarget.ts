import type { RunSummary } from '@components/Pages/Trail/trailStats'

/**
 * The course "Continue" should reopen: the unfinished one the learner worked in
 * most recently. Null when nothing is in progress.
 */
export function courseToContinue<T extends Pick<RunSummary, 'completed' | 'lastActive'>>(summaries: T[]): T | null {
  const time = (summary: T) => summary.lastActive?.getTime() ?? 0
  return summaries.filter((summary) => !summary.completed).sort((a, b) => time(b) - time(a))[0] ?? null
}
