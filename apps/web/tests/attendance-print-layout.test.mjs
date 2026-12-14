import { describe, expect, test } from 'bun:test'
import { readFileSync } from 'node:fs'

const report = readFileSync(new URL('../components/Dashboard/Attendance/ClassAttendanceReport.tsx', import.meta.url), 'utf8')

describe('the printed attendance report', () => {
  test('toolbar and paging controls are hidden when printing', () => {
    const hiddenControlBlocks = report.match(/className="[^"]*print:hidden"/g) ?? []
    expect(hiddenControlBlocks.length).toBe(2) // the toolbar and the page buttons
  })

  test('the table header repeats on every printed page and rows are not split', () => {
    expect(report).toContain('table-header-group')
    expect(report).toContain('break-inside-avoid')
  })

  test('the table is not clipped by a scroll box when printing', () => {
    expect(report).toContain('print:overflow-visible')
  })
})
