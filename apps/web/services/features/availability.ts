/**
 * Features whose code is not part of this app. Mirrors UNAVAILABLE_FEATURES in
 * apps/api/src/core/deployment_mode.py; delete a key when the phase that
 * rebuilds the feature lands.
 */
const UNAVAILABLE_FEATURES: ReadonlySet<string> = new Set([
  'sso', 'audit_logs', 'payments', 'analytics_advanced', 'scorm', 'lti', 'xapi',
  'live_sessions', 'scim', 'required_training', 'newsletter',
])

/** Whether this app ships the feature at all. Organization toggles are separate. */
export function isFeatureAvailable(featureKey: string): boolean {
  return !UNAVAILABLE_FEATURES.has(featureKey)
}
