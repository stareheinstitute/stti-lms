/**
 * What an author asks of learners on one activity, and how the screens word it.
 *
 * Mirrors apps/api/src/services/courses/requirements.py. The flags live in the
 * activity's `details`; an activity update replaces `details` as a whole, so
 * `withRequirementFlags` always starts from the details the activity already has.
 */

export const DEFAULT_WEIGHT = 10
export const MIN_WEIGHT = 1
export const MAX_WEIGHT = 100

export interface RequirementFlags {
  required: boolean
  weight: number
  isCheckpoint: boolean
  isFinal: boolean
}

export type WorkKind = 'quiz' | 'project'

/** A quiz is an assignment made only of quiz tasks; any other assignment is a mini project. */
export function workKindOf(taskTypes: string[]): WorkKind {
  return taskTypes.length > 0 && taskTypes.every((type) => type === 'QUIZ') ? 'quiz' : 'project'
}

export function clampWeight(raw: unknown): number {
  const value = typeof raw === 'number' ? raw : Number(raw)
  if (!Number.isFinite(value)) return DEFAULT_WEIGHT
  return Math.min(MAX_WEIGHT, Math.max(MIN_WEIGHT, Math.round(value)))
}

export function readRequirementFlags(details: Record<string, any> | null | undefined): RequirementFlags {
  return {
    required: details?.required === true,
    weight: details?.weight == null ? DEFAULT_WEIGHT : clampWeight(details.weight),
    isCheckpoint: details?.is_checkpoint === true,
    isFinal: details?.is_final === true,
  }
}

/**
 * `details` with the flags set and every other key kept. The weight is only
 * stored for required work (it is the only work that counts) and is dropped
 * for a quiz, which never counts.
 */
export function withRequirementFlags(
  details: Record<string, any> | null | undefined,
  flags: RequirementFlags,
  kind: WorkKind
): Record<string, any> {
  const next: Record<string, any> = { ...(details || {}) }
  next.required = flags.required
  next.is_checkpoint = flags.isCheckpoint
  next.is_final = flags.isFinal
  if (flags.required && kind === 'project') next.weight = clampWeight(flags.weight)
  else delete next.weight
  return next
}

export interface RequiredItem {
  activity_uuid: string
  name: string
  kind: WorkKind | 'other'
  weight: number | null
  handed_in: boolean
  counts_toward_result: boolean
}

export interface RequiredWorkSummary {
  items: RequiredItem[]
  locked_activity_uuids: string[]
  course_result: number | null
}

/** The first required exercise the learner still has to hand in, if any. */
export function nextRequiredItem(summary: RequiredWorkSummary | null | undefined): RequiredItem | null {
  return summary?.items.find((item) => !item.handed_in) ?? null
}

export function isLockedByRequiredWork(summary: RequiredWorkSummary | null | undefined, activityUuid: string): boolean {
  return !!summary?.locked_activity_uuids.includes(activityUuid)
}

/** "72.5" -> "72.5%", null -> null (the screen says "Not available yet"). */
export function formatResult(result: number | null | undefined): string | null {
  if (result == null) return null
  return `${Number.isInteger(result) ? result : result.toFixed(1)}%`
}

/** What the lesson heading shows for an activity: nothing when it is not required. */
export function requirementOf(
  summary: RequiredWorkSummary | null | undefined,
  activityUuid: string | undefined
): { handedIn: boolean; practice: boolean } | undefined {
  const item = summary?.items.find((entry) => entry.activity_uuid === activityUuid)
  return item ? { handedIn: item.handed_in, practice: !item.counts_toward_result } : undefined
}
