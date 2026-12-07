import { headers } from 'next/headers'
import { getCanonicalUrl } from './utils'

/**
 * Absolute canonical URL for Server Components / `generateMetadata`, built from
 * the request's host. Outside a request context (e.g. unit tests) it falls back
 * to the relative `getCanonicalUrl`.
 *
 * Lives in a `.server.ts` file because `next/headers` is server-only;
 * importing it from a module any client component reaches breaks the build.
 */
export async function getServerCanonicalUrl(orgslug: string, path: string): Promise<string> {
  try {
    const h = await headers()
    const proto = h.get('x-forwarded-proto') ?? 'https'
    const host = h.get('host')
    if (host) {
      const scheme = host.includes('localhost') || host.startsWith('127.') ? 'http' : proto
      return `${scheme}://${host}${path}`.replace(/\/+$/, '')
    }
  } catch {
    // headers() may throw outside a request context.
  }
  return getCanonicalUrl(orgslug, path)
}
