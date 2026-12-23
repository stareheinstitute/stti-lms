/**
 * The courses a learner has started and not finished, most recently studied
 * first: what "Continue learning" offers.
 */
export type ResumableRun = {
  /** The course as the trail stores it (uuid, name, thumbnail). */
  course: any
  courseUuid: string
  /** Completed activities, never more than `total`. */
  done: number
  total: number
  /** Whole number, 0 to 99. */
  percent: number
}

const timeOf = (value?: string | null) => {
  const time = value ? new Date(value).getTime() : NaN
  return Number.isNaN(time) ? 0 : time
}

function lastStudied(run: any) {
  const dates = [run?.update_date, run?.creation_date, ...(run?.steps ?? []).map((s: any) => s?.creation_date)]
  return Math.max(0, ...dates.map(timeOf))
}

export function resumableRuns(trail: any): ResumableRun[] {
  const runs: any[] = Array.isArray(trail?.runs) ? trail.runs : []
  return runs
    .map((run) => {
      const total = Number(run?.course_total_steps) || 0
      const completed = (run?.steps ?? []).filter((s: any) => s?.complete === true).length
      return { run, total, done: Math.min(completed, total) }
    })
    .filter(({ run, total, done }) => run?.course?.course_uuid && total > 0 && done < total)
    .sort((a, b) => lastStudied(b.run) - lastStudied(a.run))
    .map(({ run, total, done }) => ({
      course: run.course,
      courseUuid: run.course.course_uuid,
      done,
      total,
      percent: Math.floor((done / total) * 100),
    }))
}
