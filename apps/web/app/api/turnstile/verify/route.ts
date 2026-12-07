import { NextRequest, NextResponse } from 'next/server'
import { verifyTurnstile, clientIpFromHeaders } from '@lib/turnstile'

// Standalone Turnstile verification endpoint, used by the auth forms that call
// the backend DIRECTLY (login / forgot-password / reset-password): they verify
// the token here first, then proceed. Signup has its own gateway
// (app/api/signup) that verifies inline. Returns { ok } (200 either way) so the
// client can branch. With no secret configured it always returns ok:true.
export async function POST(request: NextRequest) {
  let token: string | null = null
  try {
    const body = await request.json()
    token = body?.token ?? null
  } catch {
    // no/invalid body → treated as missing token below
  }

  const result = await verifyTurnstile(token, clientIpFromHeaders(request.headers))
  return NextResponse.json({ ok: result.ok, reason: result.reason })
}
