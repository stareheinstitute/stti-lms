import { cookies } from 'next/headers'
import { getOrganizationContextInfoWithoutCredentials, getOrganizationContextInfoWithUUID } from '@services/organizations/orgs'

export interface ResolvedOrg {
  id: number
  slug: string
  name: string
  org_uuid: string
  logo_image?: string
  [key: string]: any
}

export interface OrgResolutionResult {
  org: ResolvedOrg | null
  source: 'cookie' | 'token' | 'none'
  error?: string
}

/**
 * Resolves the organization context, in order:
 * 1. the `LH_org` cookie the proxy sets
 * 2. an action token (password reset and email verification links)
 */
export async function resolveOrg(searchParams?: { token?: string }): Promise<OrgResolutionResult> {
  const cookieOrg = await resolveFromCookie()
  if (cookieOrg) {
    return { org: cookieOrg, source: 'cookie' }
  }

  if (searchParams?.token) {
    const tokenOrg = await resolveFromToken(searchParams.token)
    if (tokenOrg) {
      return { org: tokenOrg, source: 'token' }
    }
  }

  return { org: null, source: 'none' }
}

/** The org slug from the `LH_org` cookie, or null before the proxy set it. */
export async function getOrgSlug(): Promise<string | null> {
  const cookieStore = await cookies()
  return cookieStore.get('LH_org')?.value || null
}

/** The org the sign-in, signup and password pages are branded for. */
export const getAuthOrgSlug = getOrgSlug

// =============================================================================
// Cookie + token resolution
// =============================================================================

async function resolveFromCookie(): Promise<ResolvedOrg | null> {
  try {
    const cookieStore = await cookies()
    const orgslugCookie = cookieStore.get('LH_org')
    if (!orgslugCookie?.value) return null
    return await fetchOrgBySlug(orgslugCookie.value)
  } catch (error) {
    console.error('Error resolving org from cookie:', error)
    return null
  }
}

async function resolveFromToken(token: string): Promise<ResolvedOrg | null> {
  try {
    const payload = decodeTokenPayload(token)
    if (!payload || !payload.org_uuid) return null
    return await fetchOrgByUUID(payload.org_uuid)
  } catch (error) {
    console.error('Error resolving org from token:', error)
    return null
  }
}

/**
 * Decode JWT payload without verification. Used only to extract `org_uuid`
 * for display purposes; the action itself is verified by the backend.
 */
function decodeTokenPayload(token: string): { org_uuid?: string; email?: string; action?: string } | null {
  try {
    const parts = token.split('.')
    if (parts.length !== 3) return null
    const decoded = Buffer.from(parts[1], 'base64').toString('utf-8')
    return JSON.parse(decoded)
  } catch {
    return null
  }
}

async function fetchOrgBySlug(orgslug: string): Promise<ResolvedOrg | null> {
  try {
    const org = await getOrganizationContextInfoWithoutCredentials(orgslug)
    if (!org || org.error) return null
    return org as ResolvedOrg
  } catch (error) {
    console.error('Error fetching org by slug:', error)
    return null
  }
}

async function fetchOrgByUUID(orgUUID: string): Promise<ResolvedOrg | null> {
  try {
    const org = await getOrganizationContextInfoWithUUID(orgUUID, null, '')
    if (!org || org.error) return null
    return org as ResolvedOrg
  } catch (error) {
    console.error('Error fetching org by uuid:', error)
    return null
  }
}
