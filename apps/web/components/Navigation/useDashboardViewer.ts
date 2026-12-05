'use client'
import { useOrg } from '@components/Contexts/OrgContext'
import { useLHSession } from '@components/Contexts/LHSessionContext'
import useAdminStatus from '@components/Hooks/useAdminStatus'
import { isFeatureAvailable } from '@services/features/availability'
import type { DashboardViewer } from '@/lib/navigation/dashboardNav'
import type { CreateRights } from '@/lib/navigation/dashboardNav'

/** What the signed-in person may do in this organization's dashboard. */
export function useDashboardViewer(): DashboardViewer & CreateRights {
  const org = useOrg() as any
  const session = useLHSession() as any
  const { canManageOrg, rights } = useAdminStatus() as any
  // Org-wide areas (members, website, settings, developers) are for admins and
  // maintainers; the API refuses everyone else.
  const isOrgStaff =
    canManageOrg || rights?.organizations?.action_read === true || session?.data?.user?.is_backoffice_staff === true
  return {
    isOrgStaff,
    canSeeUsers: isOrgStaff || rights?.users?.action_read === true,
    canCreateCourse: rights?.courses?.action_create === true,
    features: org?.config?.config?.resolved_features,
    isAvailable: isFeatureAvailable,
  }
}
