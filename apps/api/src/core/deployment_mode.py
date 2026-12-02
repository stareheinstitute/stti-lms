"""
Single source of truth for deployment mode detection.

Two modes:
- 'saas': STTIHUB_SAAS=true; plan-based gating, usage limits apply
- 'oss':  everything else; features without code in this app are blocked, the rest is unlimited

The old 'ee' mode (license-driven enterprise package) no longer exists: the
package is not part of this app. 'saas' goes away with plan 00.04.
"""

from typing import Literal

from config.config import get_sttihub_config

DeploymentMode = Literal['saas', 'oss']

# Feature keys whose code is not part of this app. Plan dependencies on them
# answer 403 in 'oss' mode. Each key is deleted when the phase that rebuilds
# the feature lands (audit_logs: phase 07, analytics_advanced: phase 08).
UNAVAILABLE_FEATURES: frozenset[str] = frozenset({
    'sso', 'audit_logs', 'payments', 'analytics_advanced', 'scorm', 'lti', 'xapi', 'live_sessions',
    'playgrounds', 'scim', 'required_training', 'company_seats', 'newsletter', 'boards',
    'crm', 'crm_salesforce',
})


def get_deployment_mode() -> DeploymentMode:
    """'saas' when the saas_mode flag is set in the configuration, else 'oss'."""
    return 'saas' if get_sttihub_config().general_config.saas_mode else 'oss'


def is_multi_org_allowed() -> bool:
    """Whether more than one organization may exist (removed with 00.04)."""
    return get_deployment_mode() == 'saas'
