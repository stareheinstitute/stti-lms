'use client'
import React from 'react'
import { useTranslation } from 'react-i18next'
import { AIMark } from '@components/Objects/AI/AIBrand'
import { useSidebarPrefs } from '@components/Dashboard/Menus/sidebarWidth'
import type { DashTabItem } from '@components/Dashboard/Shared/DashTabBar/DashTabBar'
import { getUriWithOrg } from '@services/config/config'
import type { NavPage } from '@/lib/navigation/dashboardNav'

/**
 * A settings section's tab bar, built from the same page list the sidebar
 * shows. On desktop the open sidebar already lists these pages, so the bar is
 * drawn only on smaller screens and beside the collapsed rail.
 */
export function useSectionTabs(orgslug: string, pages: NavPage[], activeId: string) {
  const { t } = useTranslation()
  const { collapsed } = useSidebarPrefs()
  const tabs: DashTabItem[] = pages.map((page) => ({
    key: page.id,
    label: t(page.labelKey, { defaultValue: page.fallback }),
    icon: page.id === 'ai' ? <AIMark size={16} alt="" /> : <page.Icon size={16} />,
    href: getUriWithOrg(orgslug, '') + page.href,
    active: page.id === activeId,
    requiresPlan: page.requiresPlan,
  }))
  return { tabs, tabBarClass: collapsed ? 'mt-2 sm:mt-3 -mb-px' : 'mt-2 sm:mt-3 -mb-px lg:hidden', tabsHiddenOnDesktop: !collapsed }
}
