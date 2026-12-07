"""
Features whose code is not part of this app.
"""

# Feature keys that always answer 403. Each key is deleted when the phase that
# rebuilds the feature lands (audit_logs: phase 07, analytics_advanced: phase 08).
UNAVAILABLE_FEATURES: frozenset[str] = frozenset({
    'sso', 'audit_logs', 'payments', 'analytics_advanced', 'scorm', 'lti', 'xapi', 'live_sessions',
    'playgrounds', 'scim', 'required_training', 'company_seats', 'newsletter', 'boards',
    'crm', 'crm_salesforce',
})
