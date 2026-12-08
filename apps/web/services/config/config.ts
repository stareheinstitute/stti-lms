import { isSubdomainOf, isSameHost, isLocalhost as isLocalhostCheck } from '@services/utils/ts/hostUtils'
import { safeInternalPath } from '@services/security/url'

// Runtime configuration cache
let runtimeConfig: Record<string, string> | null = null;
let serverConfigLoaded = false;

// Lazy load runtime configuration
function loadRuntimeConfig(): Record<string, string> {
  if (typeof window !== 'undefined') {
    // Client-side: always read from window.__RUNTIME_CONFIG__ (may be injected after first call)
    if ((window as any).__RUNTIME_CONFIG__) {
      runtimeConfig = (window as any).__RUNTIME_CONFIG__;
    }
    return runtimeConfig || {};
  }

  // Server-side: cache after first successful load
  if (serverConfigLoaded && runtimeConfig) {
    return runtimeConfig;
  }

  runtimeConfig = {};

  if (typeof window === 'undefined') {
    // Server-side: try to read from runtime-config.json
    // Try multiple possible paths for standalone mode
    try {
      const fs = require('fs');
      const path = require('path');
      
      // In standalone mode, runtime-config.json is in the same directory as server.js
      // Try common possible locations relative to the current working directory and module
      const possiblePaths = [
        path.join(process.cwd(), 'runtime-config.json'),
        path.join(__dirname || process.cwd(), 'runtime-config.json'),
        path.join(__dirname || process.cwd(), '..', 'runtime-config.json'),
      ];
      
      for (const configPath of possiblePaths) {
        try {
          if (fs.existsSync(configPath)) {
            runtimeConfig = JSON.parse(fs.readFileSync(configPath, 'utf8'));
            break;
          }
        } catch {
          // Continue to next path
        }
      }
    } catch {
      // fs/path not available (client-side bundle), skip
    }
    serverConfigLoaded = true;
  }

  return runtimeConfig || {};
}

// Helper function to get config value with fallback
export const getConfig = (key: string, defaultValue: string = ''): string => {
  const config = loadRuntimeConfig();
  
  // 1. Check runtime config (from runtime-config.json or the generated runtime-config.js)
  if (config && config[key]) {
    return config[key];
  }

  // 2. Fallback to process.env (Server-side only)
  return process.env[key] || defaultValue;
};

// Helper to read a cookie value by name (client-side only)
const getCookieValue = (name: string): string | null => {
  if (typeof window === 'undefined') return null
  try {
    const match = document.cookie.match(new RegExp('(?:^|; )' + name + '=([^;]*)'))
    return match ? decodeURIComponent(match[1]) : null
  } catch {
    return null
  }
}

// Dynamic config getters - these are functions to ensure runtime values are used
// Case-insensitive: CLI installs before 1.7.0 wrote "True".
const getSTTIHUB_HTTP_PROTOCOL = () =>
  (getConfig('NEXT_PUBLIC_STTIHUB_HTTPS').toLowerCase() === 'true') ? 'https://' : 'http://'
const getSTTIHUB_BACKEND_URL = () => getConfig('NEXT_PUBLIC_STTIHUB_BACKEND_URL', 'http://localhost/')
const getSTTIHUB_DOMAIN = () => {
  // 1. Env var (backward compat for existing deploys)
  const envVal = getConfig('NEXT_PUBLIC_STTIHUB_DOMAIN')
  if (envVal) return envVal
  // 2. Cookie set by middleware from backend instance info
  const cookieVal = getCookieValue('LH_frontend_domain')
  if (cookieVal) return cookieVal
  // 3. Default
  return 'localhost'
}
const getSTTIHUB_TOP_DOMAIN = () => {
  // 1. Env var (backward compat for existing deploys)
  const envVal = getConfig('NEXT_PUBLIC_STTIHUB_TOP_DOMAIN')
  if (envVal) return envVal
  // 2. Cookie set by middleware from backend instance info
  const cookieVal = getCookieValue('LH_top_domain')
  if (cookieVal) return cookieVal
  // 3. Derive from DOMAIN by stripping port
  const domain = getSTTIHUB_DOMAIN()
  return domain.split(':')[0]
}
// PostHog product analytics, opt-in. Telemetry is OFF unless this key is set
// in the deployment env. No separate enable flag: presence of the key IS the switch.
const getPOSTHOG_KEY = () => getConfig('NEXT_PUBLIC_POSTHOG_KEY', '');
const getSTTIHUB_PLATFORM_URL = (): string | null => {
  // NEXT_PUBLIC_ variant (available client-side via runtime config)
  const pubVal = getConfig('NEXT_PUBLIC_STTIHUB_PLATFORM_URL')
  if (pubVal) return pubVal.replace(/\/+$/, '')
  // Non-prefixed variant (server-side only, backward compat)
  const val = getConfig('STTIHUB_PLATFORM_URL')
  if (val) return val.replace(/\/+$/, '')
  return null
}

// Export getter functions for dynamic runtime configuration
export const getSTTIHUB_HTTP_PROTOCOL_VAL = getSTTIHUB_HTTP_PROTOCOL
export const getSTTIHUB_BACKEND_URL_VAL = getSTTIHUB_BACKEND_URL
export const getSTTIHUB_DOMAIN_VAL = getSTTIHUB_DOMAIN
export const getSTTIHUB_TOP_DOMAIN_VAL = getSTTIHUB_TOP_DOMAIN
export const getPOSTHOG_KEY_VAL = getPOSTHOG_KEY
export const getSTTIHUB_PLATFORM_URL_VAL = getSTTIHUB_PLATFORM_URL

// Export constants for backward compatibility
// These are computed once at module load, but getConfig uses runtime values
// For middleware/proxy (where runtime is critical), use the getter functions instead
export const STTIHUB_HTTP_PROTOCOL = getSTTIHUB_HTTP_PROTOCOL()
export const STTIHUB_BACKEND_URL = getSTTIHUB_BACKEND_URL()
export const STTIHUB_DOMAIN = getSTTIHUB_DOMAIN()
export const STTIHUB_TOP_DOMAIN = getSTTIHUB_TOP_DOMAIN()

// Helper to check if we're on a custom domain (for API URL selection)
export const isOnCustomDomain = (): boolean => {
  if (typeof window === 'undefined') return false
  const hostname = window.location.hostname
  const domain = getSTTIHUB_DOMAIN()
  return !isSubdomainOf(hostname, domain) && !isSameHost(hostname, domain) && !isLocalhostCheck(hostname)
}

// Optional server-only backend base (e.g. `http://sttihub-api-svc:80/`, same
// shape as NEXT_PUBLIC_STTIHUB_BACKEND_URL). When set, server-side fetches
// reach the API over the internal network instead of going back out through the
// public load balancer. Never exposed to the browser.
const getInternalBackendUrl = (): string | null => {
  if (typeof window !== 'undefined') return null
  const value = process.env.STTIHUB_INTERNAL_API_URL
  return value ? value.replace(/\/+$/, '') : null
}

// Derive API URL from backend URL (with backward compat for NEXT_PUBLIC_STTIHUB_API_URL)
const deriveAPIUrl = (): string => {
  const internalBackendUrl = getInternalBackendUrl()
  if (internalBackendUrl) return `${internalBackendUrl}/api/v1/`
  // Backward compat: if explicit API URL is set, use it
  const explicitApiUrl = getConfig('NEXT_PUBLIC_STTIHUB_API_URL')
  if (explicitApiUrl) return explicitApiUrl
  // Derive from backend URL
  const backendUrl = getSTTIHUB_BACKEND_URL().replace(/\/+$/, '')
  return `${backendUrl}/api/v1/`
}

// For direct usage, these call the getters
export const getAPIUrl = () => {
  // On custom domains (client-side), use relative path to go through Next.js proxy
  // This ensures cookies work correctly (same-origin)
  if (isOnCustomDomain()) {
    return '/api/v1/'
  }
  return deriveAPIUrl()
}

// Server-side only - always returns full URL (never relative path)
// Use this in Server Components, API routes, and server-side data fetching
export const getServerAPIUrl = () => {
  return deriveAPIUrl()
}

export const getBackendUrl = () => getSTTIHUB_BACKEND_URL()

// Server-side only: backend base without a trailing slash, over the internal
// network when STTIHUB_INTERNAL_API_URL is set. For route handlers that
// proxy to the API; never use it for URLs sent to the browser.
export const getServerBackendUrl = (fallback = 'http://localhost/'): string =>
  getInternalBackendUrl() || (getConfig('NEXT_PUBLIC_STTIHUB_BACKEND_URL') || fallback).replace(/\/+$/, '')

/**
 * Build a URL on the platform domain (e.g. sttihub-app.example).
 * Use this for links that should point to the main platform site,
 * not this app (e.g. account management).
 * Returns null when platform URL is not configured.
 */
export const getPlatformUrl = (path: string): string | null => {
  const platformUrl = getSTTIHUB_PLATFORM_URL()
  if (!platformUrl) return null
  return `${platformUrl}${path}`
}

/**
 * A path within the app. The app serves one institute from one host, so the
 * link is always relative and `orgslug` does not change it.
 */
export const getUriWithOrg = (_orgslug: string, path: string) => safeInternalPath(path)

/**
 * Same as `getUriWithOrg`, but always returns an absolute URL.
 *
 * `getUriWithOrg` returns a relative path. That is right for in-app links, but wrong for links
 * meant to be shared outside the app (invite/signup links copied to the
 * clipboard, emails, ...) where the host must be part of the URL.
 */
export const getAbsoluteUriWithOrg = (orgslug: string, path: string) => {
  const uri = getUriWithOrg(orgslug, path)

  // Client-side: the current origin is the app's host.
  if (typeof window !== 'undefined') {
    return `${window.location.origin}${uri}`
  }

  // Server-side fallback
  const explicitDomain = getConfig('NEXT_PUBLIC_STTIHUB_DOMAIN')
  if (explicitDomain) {
    const protocol = getSTTIHUB_HTTP_PROTOCOL()
    return `${protocol}${explicitDomain}${uri}`
  }
  return uri
}

export const getUriWithoutOrg = (path: string) => {
  // Client-side: always use current origin
  if (typeof window !== 'undefined') {
    return `${window.location.origin}${path}`
  }

  // Server-side fallback
  const explicitDomain = getConfig('NEXT_PUBLIC_STTIHUB_DOMAIN')
  if (explicitDomain) {
    const protocol = getSTTIHUB_HTTP_PROTOCOL()
    return `${protocol}${explicitDomain}${path}`
  }
  // No explicit domain configured: return relative path to avoid hardcoded 'localhost' URLs
  return path
}

/**
 * Build a URI on the configured domain.
 * Useful for OAuth redirect URIs where only one fixed URI can be registered
 * (e.g., Stripe Connect requires exact redirect_uri matching).
 */
export const getMainDomainUri = (path: string) => {
  const protocol = getSTTIHUB_HTTP_PROTOCOL()
  const domain = getSTTIHUB_DOMAIN()
  return `${protocol}${domain}${path}`
}

export type DeploymentMode = 'saas' | 'oss' | 'ee'

/**
 * Always 'oss': there is one way to run this app. Known debt (phase 00): UI
 * written for the hosted editions (view-as, the audit log, product signals, the
 * hosted-only AI switches) still asks, and should be deleted along with this.
 */
export const getDeploymentMode = (): DeploymentMode => 'oss'

/**
 * True where the API runs as short-lived functions (Vercel): features that need
 * a long-running server are not offered there.
 */
export const isServerless = () => getConfig('NEXT_PUBLIC_STTIHUB_SERVERLESS') === 'true'

/** Serverless installations run code only if a code runner was set up. */
export const canRunCode = () =>
  !isServerless() || getConfig('NEXT_PUBLIC_STTIHUB_CODE_RUNNER') === 'true'

// Collaboration server WebSocket URL
export const getCollabUrl = () => getConfig('NEXT_PUBLIC_COLLAB_URL', 'ws://localhost:4000')

export const getDefaultOrg = () => {
  // 1. Env var (backward compat)
  const envVal = getConfig('NEXT_PUBLIC_STTIHUB_DEFAULT_ORG')
  if (envVal) return envVal
  // 2. Client-side: read cookie set by middleware
  const cookieVal = getCookieValue('LH_default_org')
  if (cookieVal) return cookieVal
  // 3. Default
  return 'default'
}



