import type { WaitingHandIn } from '@services/assessment/grading'

/**
 * Where a waiting hand-in stands, in the words a teacher acts on:
 * - manual: AI grading is off for this assignment, so it is yours to grade.
 * - needs_teacher: the AI tried and could not grade it; read the reason, grade it or retry.
 * - suggestion_ready: the AI left a draft grade for you to check and apply.
 * - queued: the AI has not got to it yet (it waits its turn and the daily limit).
 */
export type QueueState = 'manual' | 'needs_teacher' | 'suggestion_ready' | 'queued'

export function queueStateOf(row: Pick<WaitingHandIn, 'ai_mode' | 'ai_status' | 'ai_error'>): QueueState {
  if (row.ai_mode === 'OFF') return 'manual'
  if (row.ai_error) return 'needs_teacher'
  if (row.ai_status) return 'suggestion_ready'
  return 'queued'
}

/** A retry only makes sense when the AI is on and the last attempt failed or has not started. */
export function canRetry(row: Pick<WaitingHandIn, 'ai_mode' | 'ai_status' | 'ai_error'>): boolean {
  const state = queueStateOf(row)
  return state === 'needs_teacher' || state === 'queued'
}

const ORDER: Record<QueueState, number> = { needs_teacher: 0, suggestion_ready: 1, queued: 2, manual: 3 }

/** Rows that need a person first, then the rest; oldest hand-in first inside each group. */
export function sortQueue<T extends WaitingHandIn>(rows: T[]): T[] {
  return [...rows].sort(
    (a, b) =>
      ORDER[queueStateOf(a)] - ORDER[queueStateOf(b)] ||
      new Date(a.handed_in_at).getTime() - new Date(b.handed_in_at).getTime()
  )
}
