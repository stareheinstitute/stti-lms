/** Wall-clock times in a named time zone, without a date library. */

function offsetMinutes(instant: Date, zone: string): number {
  const parts = new Intl.DateTimeFormat('en-US', {
    timeZone: zone,
    hourCycle: 'h23',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  }).formatToParts(instant)
  const get = (type: string) => Number(parts.find((part) => part.type === type)?.value)
  const asUtc = Date.UTC(get('year'), get('month') - 1, get('day'), get('hour'), get('minute'), get('second'))
  return (asUtc - Math.floor(instant.getTime() / 1000) * 1000) / 60000
}

/** The UTC instant at which `date` ("2026-03-02") and `time` ("09:00") show on a wall clock in `zone`. */
export function zonedToUtcIso(date: string, time: string, zone: string): string {
  const [year, month, day] = date.split('-').map(Number)
  const [hour, minute] = time.split(':').map(Number)
  const guess = Date.UTC(year, month - 1, day, hour, minute)
  let utc = guess - offsetMinutes(new Date(guess), zone) * 60000
  utc = guess - offsetMinutes(new Date(utc), zone) * 60000
  return new Date(utc).toISOString()
}

export function formatInZone(iso: string, zone: string, locale: string): { day: string; time: string } {
  const instant = new Date(iso)
  return {
    day: new Intl.DateTimeFormat(locale, { timeZone: zone, weekday: 'short', day: 'numeric', month: 'short' }).format(instant),
    time: new Intl.DateTimeFormat(locale, { timeZone: zone, hour: '2-digit', minute: '2-digit' }).format(instant),
  }
}
