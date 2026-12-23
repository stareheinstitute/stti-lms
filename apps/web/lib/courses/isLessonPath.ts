/**
 * Whether the path is a lesson (`/course/<id>/activity/<id>`). Lessons bring
 * their own top bar, so the site header and footer step aside. The course-end
 * screen is not a lesson and keeps them.
 */
export function isLessonPath(pathname: string | null | undefined): boolean {
  const match = pathname?.match(/\/course\/[^/]+\/activity\/([^/]+)\/?$/)
  return !!match && match[1] !== 'end'
}
