/** Strip the org prefix proxy routing may leave on a path, so /orgs/x/courses and /courses compare equal. */
export function pagePath(pathname: string) {
  return pathname.replace(/^\/orgs\/[^/]+/, '') || '/'
}

/** Whether the learner page at `path` (already stripped) belongs to the link `href`. */
export function isCurrentLearnerPage(path: string, href: string) {
  const target = pagePath(new URL(href, 'http://x').pathname)
  if (target === '/') return path === '/'
  return path === target || path.startsWith(target + '/') ||
    // A course or path page belongs to its catalog link.
    (target === '/courses' && path.startsWith('/course/')) ||
    (target === '/paths' && path.startsWith('/path/'))
}
