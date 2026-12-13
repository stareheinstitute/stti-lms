import { describe, expect, test } from 'bun:test'
import { zonedToUtcIso } from '../components/Dashboard/Classes/zonedTime.ts'

describe('zonedToUtcIso', () => {
  test('Nairobi is three hours ahead of UTC all year', () => {
    expect(zonedToUtcIso('2026-03-02', '09:00', 'Africa/Nairobi')).toBe('2026-03-02T06:00:00.000Z')
  })

  test('London follows daylight saving time', () => {
    expect(zonedToUtcIso('2026-01-12', '09:00', 'Europe/London')).toBe('2026-01-12T09:00:00.000Z')
    expect(zonedToUtcIso('2026-07-13', '09:00', 'Europe/London')).toBe('2026-07-13T08:00:00.000Z')
  })

  test('a time west of Greenwich moves later in UTC', () => {
    expect(zonedToUtcIso('2026-01-12', '20:30', 'America/New_York')).toBe('2026-01-13T01:30:00.000Z')
  })
})
