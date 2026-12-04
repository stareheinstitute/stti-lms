'use client'
import React, { use } from 'react'
import { useSelectedLayoutSegment } from 'next/navigation'
import { useTranslation } from 'react-i18next'
import { Buildings } from '@phosphor-icons/react'
import { Breadcrumbs } from '@components/Objects/Breadcrumbs/Breadcrumbs'
import { DashTabBar } from '@components/Dashboard/Shared/DashTabBar/DashTabBar'
import { useSectionTabs } from '@components/Navigation/useSectionTabs'
import { ORGANIZATION_PAGES } from '@/lib/navigation/dashboardNav'
import { DEFAULT_SETTINGS_TAB, isMovedSubpage } from './settingsTabs'

type LayoutParams = { orgslug: string }

const P = 'dashboard.organization.settings.pages'

// Header copy per tab. Keys already exist in the locales; the fallbacks are
// the inline English the old page used.
const TAB_COPY: Record<string, { title: string; subtitle: string; titleFallback?: string; subtitleFallback?: string }> = {
  overview: { title: `${P}.overview.title`, subtitle: `${P}.overview.subtitle` },
  general: { title: `${P}.general.title`, subtitle: `${P}.general.subtitle` },
  branding: { title: `${P}.branding.title`, subtitle: `${P}.branding.subtitle` },
  menu: {
    title: `${P}.menu.title`,
    subtitle: `${P}.menu.subtitle`,
    titleFallback: 'Public menu',
    subtitleFallback: 'Choose and order the links shown in your public navigation',
  },
  landing: { title: `${P}.landing.title`, subtitle: `${P}.landing.subtitle` },
  ai: {
    title: `${P}.ai.title`,
    subtitle: `${P}.ai.subtitle`,
    titleFallback: 'AI Features',
    subtitleFallback: 'Configure AI capabilities for your organization',
  },
  analytics: { title: `${P}.analytics.title`, subtitle: `${P}.analytics.subtitle` },
  integrations: { title: 'crm.page.title', subtitle: 'crm.page.subtitle' },
  other: { title: `${P}.other.title`, subtitle: `${P}.other.subtitle` },
  danger: {
    title: `${P}.danger.title`,
    subtitle: `${P}.danger.subtitle`,
    titleFallback: 'Danger Zone',
    subtitleFallback: 'Irreversible and destructive actions for this organization',
  },
}

// The header and tab bar live in a layout so switching tabs only swaps the
// body: the header stays mounted instead of flashing on every navigation.
export default function OrgSettingsLayout(props: { children: React.ReactNode; params: Promise<LayoutParams> }) {
  const { t } = useTranslation()
  const params = use(props.params)
  const segment = useSelectedLayoutSegment() ?? DEFAULT_SETTINGS_TAB

  const { tabs, tabBarClass, tabsHiddenOnDesktop } = useSectionTabs(params.orgslug, ORGANIZATION_PAGES, segment)

  // Legacy subpages redirect from the page; skip the header so it never flashes.
  if (isMovedSubpage(segment)) return <>{props.children}</>

  const copy = TAB_COPY[segment] ?? TAB_COPY[DEFAULT_SETTINGS_TAB]
  return (
    <div className="h-screen w-full bg-[#f8f8f8] grid grid-rows-[auto_1fr] grid-cols-1 overflow-hidden">
      <header className="px-4 sm:px-10 bg-white nice-shadow z-10 relative min-w-0">
        <div className="pt-4 sm:pt-6 flex flex-col gap-4">
          <Breadcrumbs
            items={[{ label: t('common.organization'), href: `/dash/org/settings/${DEFAULT_SETTINGS_TAB}`, icon: <Buildings size={14} /> }]}
          />
          <div className="min-w-0">
            <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-neutral-900 truncate">
              {t(copy.title, { defaultValue: copy.titleFallback ?? copy.title })}
            </h1>
            <p className="mt-1 text-sm text-neutral-500">
              {t(copy.subtitle, { defaultValue: copy.subtitleFallback ?? copy.subtitle })}
            </p>
          </div>
        </div>
        <DashTabBar className={tabBarClass} tabs={tabs} />
        {tabsHiddenOnDesktop && <div aria-hidden className="hidden h-4 lg:block" />}
      </header>
      {/* The scroll container: StickySaveBar docks to its bottom edge. */}
      <div id="org-settings-scroll" className="min-w-0 overflow-y-auto overflow-x-hidden">
        {props.children}
      </div>
    </div>
  )
}
