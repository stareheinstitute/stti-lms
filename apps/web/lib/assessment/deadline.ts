/**
 * The assignment deadline as the form edits it: a date and an optional time.
 *
 * The API stores `due_date` as ISO text. A date alone means the end of that day;
 * with a time ("2026-03-04T17:30") it is that moment in the server's local zone.
 */

export interface DueParts {
  date: string // YYYY-MM-DD or ''
  time: string // HH:MM or ''
}

export function splitDueDate(raw: string | null | undefined): DueParts {
  const text = (raw ?? '').trim()
  const match = /^(\d{4}-\d{2}-\d{2})(?:[T ](\d{2}:\d{2}))?/.exec(text)
  if (!match) return { date: '', time: '' }
  return { date: match[1], time: match[2] ?? '' }
}

/** Date alone, or date and time; a time without a date is meaningless and dropped. */
export function joinDueDate(parts: DueParts): string | null {
  if (!parts.date) return null
  return parts.time ? `${parts.date}T${parts.time}` : parts.date
}

/** "2 hours late, 20% off" for a hand-in made after the deadline; null when on time. */
export function lateSummary(
  lateMinutes: number | null | undefined,
  penaltyPercent: number | null | undefined
): { minutes: number; penaltyPercent: number } | null {
  if (!lateMinutes || lateMinutes <= 0) return null
  return { minutes: lateMinutes, penaltyPercent: Math.max(0, penaltyPercent ?? 0) }
}

/** Whole days and hours for a late hand-in: 1500 -> { days: 1, hours: 1 }. */
export function lateDuration(minutes: number): { days: number; hours: number; minutes: number } {
  const days = Math.floor(minutes / 1440)
  const hours = Math.floor((minutes % 1440) / 60)
  return { days, hours, minutes: minutes % 60 }
}

/** `<input type="datetime-local">` value for "now + 1 day", the usual extension default. */
export function defaultExtensionValue(now: Date, base: Date | null): string {
  const start = base && base.getTime() > now.getTime() ? base : now
  const next = new Date(start.getTime() + 24 * 60 * 60 * 1000)
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${next.getFullYear()}-${pad(next.getMonth() + 1)}-${pad(next.getDate())}T${pad(next.getHours())}:${pad(next.getMinutes())}`
}
