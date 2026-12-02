'use client'
import { useOrg } from '@components/Contexts/OrgContext'
import { isWhiteLabelPlan } from '@services/plans/plans'
import { usePlan } from '@components/Hooks/usePlan'
import { showSttiHubBranding } from '@/lib/branding'

export { isWhiteLabelPlan, showSttiHubBranding }

export function useShowSttiHubBranding(): boolean {
  const org = useOrg() as any
  const plan = usePlan()
  return showSttiHubBranding(org, plan)
}
