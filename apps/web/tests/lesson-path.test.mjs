// Lesson pages drop the site header and footer. A wrong match here would strip
// the navigation from a page that has no top bar of its own.
import { describe, expect, test } from 'bun:test'
import { isLessonPath } from '../lib/courses/isLessonPath'

describe('isLessonPath', () => {
  test('a lesson is one, with or without an org prefix or a trailing slash', () => {
    expect(isLessonPath('/course/abc/activity/def')).toBe(true)
    expect(isLessonPath('/orgs/starehe/course/abc/activity/def/')).toBe(true)
  })

  test('the course-end screen, the editor and the course page keep the site header', () => {
    expect(isLessonPath('/course/abc/activity/end')).toBe(false)
    expect(isLessonPath('/course/abc/activity/def/edit')).toBe(false)
    expect(isLessonPath('/course/abc')).toBe(false)
    expect(isLessonPath(null)).toBe(false)
  })
})
