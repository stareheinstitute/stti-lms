import { getAPIUrl } from './services/config/config'
import { NextResponse, userAgent } from 'next/server'
import type { NextRequest } from 'next/server'
import { isThirdPartyRelayPath, withoutCredentialHeaders } from './lib/thirdPartyRelay'
import { landingDecision, threadRedirect } from './lib/seo/legacyRedirect'
import { healSessionMarker } from './lib/auth/sessionMarker'
import { seoRouteFor } from './lib/seo/publicRoutes'

// The app serves one institute, so every request resolves to the instance's
// default organization. Nothing is read from the Host header to choose it.

interface InstanceInfo {
  default_org_slug: string
  frontend_domain: string
  top_domain: string
  // Set when the backend couldn't be reached and the defaults below stand in.
  fallback?: true
}

// Cached instance info from backend (30-second TTL). Once the cache holds a
// real answer, a stale entry is served immediately while one shared background
// fetch refreshes it, so no request waits on /instance/info after the first.
let _instanceCache: { data: InstanceInfo; ts: number } | null = null
let _instanceFetch: Promise<InstanceInfo> | null = null
const INSTANCE_CACHE_TTL = 30 * 1000
// How long a failed lookup is remembered, so an API outage doesn't make every
// request sit out the 3 s timeout.
const INSTANCE_RETRY_AFTER = 5 * 1000

const FALLBACK_INSTANCE_INFO: InstanceInfo = {
  default_org_slug: 'default',
  frontend_domain: 'localhost:3000',
  top_domain: 'localhost',
  fallback: true,
}

function fetchInstanceInfo(): Promise<InstanceInfo> {
  if (_instanceFetch) return _instanceFetch
  _instanceFetch = (async () => {
    try {
      const apiUrl = getAPIUrl()
      const res = await fetch(`${apiUrl}instance/info`, { signal: AbortSignal.timeout(3000) })
      if (res.ok) {
        _instanceCache = { data: await res.json(), ts: Date.now() }
        return _instanceCache.data
      }
    } catch {
      // Backend unavailable; use safe defaults
    }
    // Keep serving the last real answer if there is one, otherwise the
    // defaults. Either way, try again shortly.
    const data =
      _instanceCache && !_instanceCache.data.fallback ? _instanceCache.data : FALLBACK_INSTANCE_INFO
    _instanceCache = { data, ts: Date.now() - INSTANCE_CACHE_TTL + INSTANCE_RETRY_AFTER }
    return data
  })().finally(() => {
    _instanceFetch = null
  })
  return _instanceFetch
}

async function getInstanceInfo(): Promise<InstanceInfo> {
  const cached = _instanceCache
  if (cached && Date.now() - cached.ts < INSTANCE_CACHE_TTL) {
    return cached.data
  }
  if (cached && !cached.data.fallback) {
    // Stale but real: answer now, refresh in the background.
    void fetchInstanceInfo()
    return cached.data
  }
  // Nothing real yet (first request, or the backend was down): wait for it.
  return fetchInstanceInfo()
}

// =============================================================================
// Cookies
// =============================================================================

// Cookies are only (re)sent when the browser doesn't already hold the value,
// which keeps a row of Set-Cookie headers off nearly every response.
function setHostCookie(
  req: NextRequest,
  response: NextResponse,
  name: string,
  value: string,
) {
  if (req.cookies.get(name)?.value === value) return
  response.cookies.set({ name, value, path: '/' })
}

function setOrgCookie(req: NextRequest, response: NextResponse, info: InstanceInfo) {
  setHostCookie(req, response, 'LH_org', info.default_org_slug)
}

function setInstanceCookies(req: NextRequest, response: NextResponse, info: InstanceInfo) {
  setHostCookie(req, response, 'LH_default_org', info.default_org_slug)
  setHostCookie(req, response, 'LH_frontend_domain', info.frontend_domain)
  setHostCookie(req, response, 'LH_top_domain', info.top_domain)
}

// Org-context headers the per-org metadata route handlers trust. Only the proxy
// may set them; incoming copies are stripped before forwarding.
const ORGSLUG_HEADERS = ['x-feed-orgslug', 'x-sitemap-orgslug', 'x-robots-orgslug', 'x-seo-orgslug', 'x-seo-params']

// =============================================================================
// Middleware
// =============================================================================

export const config = {
  matcher: [
    /*
     * Match all paths except for:
     * 1. /api routes
     * 2. /_next (Next.js internals)
     * 3. /fonts (inside /public)
     * 4. Umami Analytics
     * 5. /examples and /emails (inside /public; /emails holds email images)
     * 6. all root files inside /public (e.g. /favicon.ico)
     * 7. /embed (activity embeds)
     * 8. /lhrel (PostHog reverse proxy; must reach the next.config rewrite
     *    untouched; otherwise the middleware mis-routes it and ingestion 404s.
     *    Named neutrally because filter lists target PostHog's usual /ingest)
     *
     * /lhrel and /monitoring are matched again below on their own, only so
     * the credentials can be stripped before the rewrite forwards them.
     */
    '/((?!api|_next|fonts|umami|lhrel|examples|emails/|embed|monitoring|[\\w-]+\\.\\w+).*)',
    '/lhrel/:path*',
    '/monitoring/:path*',
    '/sitemap.xml',
    '/robots.txt',
    // Per-org feeds, llms.txt, manifest, IndexNow key, Markdown home (see lib/seo/publicRoutes).
    '/(feed\\.xml|feed\\.atom|feed\\.json|rss\\.xml|llms\\.txt|llms-full\\.txt|manifest\\.webmanifest|index\\.md)',
    '/:indexnow([A-Za-z0-9-]{8,64})\\.txt',
    '/payments/stripe/connect/oauth',
    '/podcast/:path*/feed',
    '/course/:path*/updates/feed',
  ],
}

export default async function proxy(req: NextRequest) {
  const response = await route(req)
  // Signed in for the server but not for the client: give the client its
  // marker back so it restores the session (see lib/auth/sessionMarker).
  if (response && !isThirdPartyRelayPath(req.nextUrl.pathname)) healSessionMarker(req, response)
  return response
}

async function route(req: NextRequest) {
  // PostHog / Sentry relays: these are external rewrites that would otherwise
  // hand the browser's session cookies to a third party. Drop credentials and
  // let the rewrite run; no tenancy routing applies to them.
  if (isThirdPartyRelayPath(req.nextUrl.pathname)) {
    return NextResponse.next({ request: { headers: withoutCredentialHeaders(req.headers) } })
  }

  const instance = await getInstanceInfo()
  const { pathname, search } = req.nextUrl

  // SEO: canonicalize mixed-case top-level route names (/Login → /login). Scoped
  // to KNOWN static routes only so it never lowercases data-bearing segments
  // (org slugs, course/activity UUIDs, media paths).
  const CANONICAL_LOWER = new Set([
    '/login', '/signup', '/forgot', '/reset', '/verify-email',
    '/home',
  ])
  if (pathname !== pathname.toLowerCase() && CANONICAL_LOWER.has(pathname.toLowerCase())) {
    return NextResponse.redirect(new URL(`${pathname.toLowerCase()}${search}`, req.url), 308)
  }

  // -------------------------------------------------------------------------
  // 2. /home: sign-in, signup and verify paths default to it; the institute's
  //    home page is `/`.
  // -------------------------------------------------------------------------
  if (pathname === '/home' || pathname === '/home/') {
    return NextResponse.redirect(new URL(`/${search}`, req.url))
  }

  // -------------------------------------------------------------------------
  // 3. Auth pages: set the org cookies, rewrite to /auth
  // -------------------------------------------------------------------------
  const authPaths = ['/login', '/signup', '/reset', '/forgot', '/verify-email']
  if (authPaths.includes(pathname)) {
    const hasSession = !!req.cookies.get('LH_session')?.value

    // A logged-in user has no business on /login, so bounce them home (the
    // page itself re-verifies, so this is a best-effort UX shortcut). Not when
    // they arrive with a pending second factor: a sign-in link for another
    // account hands its 2FA step over here, and bouncing would drop it.
    if (pathname === '/login' && hasSession && !req.nextUrl.searchParams.has('mfa_token')) {
      return NextResponse.redirect(new URL('/', req.url))
    }

    // `/signup` stays open to a signed-in visitor: it is also the JOIN screen
    // that every invite link points at.
    const response = NextResponse.rewrite(new URL(`/auth${pathname}${search}`, req.url))
    setOrgCookie(req, response, instance)
    setInstanceCookies(req, response, instance)
    return response
  }

  // -------------------------------------------------------------------------
  // 4. Auth callbacks: pass through without org rewrite
  // -------------------------------------------------------------------------
  if (
    pathname.startsWith('/auth/sso/')
    || pathname.startsWith('/auth/callback/')
    || pathname.startsWith('/auth/token-exchange')
    // Consent screen for AI apps connecting over MCP.
    || pathname === '/oauth/consent'
    // Where a member approves a sensitive action an AI app asked for.
    || pathname === '/oauth/approve'
  ) {
    const response = NextResponse.rewrite(new URL(`${pathname}${search}`, req.url))
    setInstanceCookies(req, response, instance)
    return response
  }

  // Magic login links are emailed as /auth/magic?token=…, already the internal
  // path, so it needs a pass-through of its own. Without one it fell to the
  // tenant catch-all, was rewritten to /orgs/{slug}/auth/magic, and every
  // emailed link 404'd. The org cookie is set (unlike the callbacks above)
  // because the page finishes through /redirect_from_auth, which reads it.
  if (pathname === '/auth/magic') {
    const response = NextResponse.rewrite(new URL(`${pathname}${search}`, req.url))
    setOrgCookie(req, response, instance)
    setInstanceCookies(req, response, instance)
    return response
  }

  // -------------------------------------------------------------------------
  // 5. Standalone editors / boards: bypass org rewrite
  // -------------------------------------------------------------------------
  if (pathname.match(/^\/course\/[^/]+\/activity\/[^/]+\/edit$/)) {
    return NextResponse.rewrite(new URL(`/editor${pathname}`, req.url))
  }
  if (pathname.startsWith('/board/')) {
    const response = NextResponse.rewrite(new URL(pathname + search, req.url))
    setInstanceCookies(req, response, instance)
    return response
  }
  if (pathname.startsWith('/editor/playground/')) {
    const response = NextResponse.rewrite(new URL(pathname + search, req.url))
    setInstanceCookies(req, response, instance)
    return response
  }

  // -------------------------------------------------------------------------
  // 6. Stripe Connect OAuth callback: served as-is, never rewritten into an
  //    org route. The page reads code/state itself.
  // -------------------------------------------------------------------------
  if (req.nextUrl.pathname.startsWith('/payments/stripe/connect/oauth')) {
    return NextResponse.rewrite(new URL(pathname + search, req.url))
  }

  // -------------------------------------------------------------------------
  // 7. Health check
  // -------------------------------------------------------------------------
  if (pathname.startsWith('/health')) {
    return NextResponse.rewrite(new URL(`/api/health`, req.url))
  }

  // -------------------------------------------------------------------------
  // 8. Auth redirect bridge (return path after sign-in)
  // -------------------------------------------------------------------------
  if (pathname === '/redirect_from_auth') {
    const params = new URLSearchParams(req.nextUrl.searchParams)

    const rawNext = params.get('next')
    params.delete('next')

    // Every auth flow forwards where the user was headed as ?next. Landing them
    // on "/" instead threw that away, so a deep link that prompted a sign-in
    // never returned there.
    //
    // Resolve the candidate and compare origins rather than pattern-matching the
    // raw string: this is an open-redirect sink, and a prefix test lets through
    // anything the URL parser later normalises into another origin ("//evil",
    // "/\evil", encoded control characters). Only the path survives.
    const baseOrigin = new URL(req.url).origin
    let dest = '/'
    if (rawNext) {
      try {
        const candidate = new URL(rawNext, baseOrigin)
        if (candidate.origin === baseOrigin) {
          dest = `${candidate.pathname}${candidate.search}${candidate.hash}`
        }
      } catch {
        // Unparseable; fall back to the root.
      }
    }

    const redirectUrl = new URL(dest, req.url)
    const remaining = params.toString()
    if (remaining) {
      redirectUrl.search = redirectUrl.search
        ? `${redirectUrl.search}&${remaining}`
        : remaining
    }
    return NextResponse.redirect(redirectUrl)
  }

  // -------------------------------------------------------------------------
  // 9. Per-org metadata endpoints (sitemap, robots, podcast + course feeds)
  // -------------------------------------------------------------------------
  // The route handlers read the org from a REQUEST header. It used to be set on
  // the response, where the handler never saw it, so these endpoints 400'd.
  // Any client-sent copy is dropped first so only the proxy's value counts.
  const orgslugRequestHeaders = (name: string, slug: string) => {
    const headers = new Headers(req.headers)
    for (const h of ORGSLUG_HEADERS) headers.delete(h)
    headers.set(name, slug)
    return { request: { headers } }
  }
  // Podcast feeds moved to the shared feed handler (seoRouteFor, below).
  if (pathname.match(/^\/course\/([^/]+)\/updates\/feed$/)) {
    const feedUrl = new URL(`/api${pathname}`, req.url)
    return NextResponse.rewrite(feedUrl, orgslugRequestHeaders('X-Feed-Orgslug', instance.default_org_slug))
  }
  if (pathname.startsWith('/sitemap.xml')) {
    const sitemapUrl = new URL(`/api/sitemap${search}`, req.url)
    return NextResponse.rewrite(sitemapUrl, orgslugRequestHeaders('X-Sitemap-Orgslug', instance.default_org_slug))
  }
  // Feeds (RSS/Atom/JSON), llms.txt, Markdown alternates, manifest, IndexNow key.
  const seoRoute = seoRouteFor(pathname, search)
  if (seoRoute) {
    const target = new URL(seoRoute, req.url)
    const init = orgslugRequestHeaders('X-Seo-Orgslug', instance.default_org_slug)
    // Route handlers see the original URL's query on a rewrite, so the
    // handler's parameters travel in a header only the proxy may set.
    init.request.headers.set('X-Seo-Params', target.search.replace(/^\?/, ''))
    return NextResponse.rewrite(target, init)
  }
  if (pathname === '/robots.txt') {
    const robotsUrl = new URL(`/api/robots`, req.url)
    return NextResponse.rewrite(robotsUrl, orgslugRequestHeaders('X-Robots-Orgslug', instance.default_org_slug))
  }

  // -------------------------------------------------------------------------
  // 10. Everything else lives under /orgs/{slug}
  // -------------------------------------------------------------------------
  const slug = instance.default_org_slug
  // SEO: uuid URLs of resources with a slug (and, for crawlers, old slugs)
  // 308 to the slug URL; crawlers get a real 404 for missing resources.
  // Old uuid thread URLs: 301 to the readable /community/{key}/{id}-{slug}.
  const thread = await threadRedirect(getAPIUrl(), slug, pathname, fetch, Date.now(), { isBot: userAgent(req).isBot })
  if (thread) {
    return NextResponse.redirect(new URL(`${thread}${search}`, req.url), 301)
  }
  const landing = await landingDecision(getAPIUrl(), slug, pathname, { isBot: userAgent(req).isBot })
  if (landing && 'redirect' in landing) {
    return NextResponse.redirect(new URL(`${landing.redirect}${search}`, req.url), 308)
  }
  if (landing && 'notFound' in landing) {
    // No route matches this path, so Next renders the 404 page with a 404 status.
    return NextResponse.rewrite(new URL(`/orgs/${slug}/_missing${pathname}`, req.url))
  }
  // `${search}` is load-bearing: a rewrite destination built from an absolute
  // path drops the base URL's query, and Next treats the destination's search
  // as the request's. Every other branch above appends it; this one did not, so
  // org-scoped pages lost their query string (?page, ?q, ?tab, …).
  const response = NextResponse.rewrite(new URL(`/orgs/${slug}${pathname}${search}`, req.url))
  setOrgCookie(req, response, instance)
  setInstanceCookies(req, response, instance)
  return response
}
