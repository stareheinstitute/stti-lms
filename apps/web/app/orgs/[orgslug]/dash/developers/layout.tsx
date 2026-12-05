'use client'
import React, { use } from 'react'
import { useSelectedLayoutSegment } from 'next/navigation'
import { useTranslation } from 'react-i18next'
import { ArrowUpRight, Terminal } from '@/lib/icons'
import { Breadcrumbs } from '@components/Objects/Breadcrumbs/Breadcrumbs'
import { DashTabBar } from '@components/Dashboard/Shared/DashTabBar/DashTabBar'
import { useSectionTabs } from '@components/Navigation/useSectionTabs'
import { developerPages } from '@/lib/navigation/dashboardNav'
import { buttonClass } from '@components/Dashboard/Shared/DashKit/DashKit'
import { DOCS } from '@components/Dashboard/Pages/Org/Developers/devKit'
import { isFeatureAvailable } from '@services/features/availability'

type LayoutParams = { orgslug: string }

// The header's docs button points at the page for the open tab.
const TAB_DOCS: Record<string, string> = {
  api: DOCS.apiOverview,
  mcp: DOCS.mcp,
  automations: DOCS.webhooks,
  domains: DOCS.domains,
  sso: DOCS.sso,
  lti: DOCS.lti,
}

// Header copy per page; which pages exist comes from the navigation model.
const headerCopy = (t: any): Record<string, { title: string; subtitle: string }> => ({
  overview: { title: t('dashboard.developers.home.page_title'), subtitle: t('dashboard.developers.home.page_subtitle') },
  api: {
    title: t('dashboard.organization.settings.pages.api.title', { defaultValue: 'API Access' }),
    subtitle: t('dashboard.organization.settings.pages.api.subtitle', { defaultValue: 'Manage API tokens and access' }),
  },
  mcp: { title: t('dashboard.organization.settings.pages.mcp.title'), subtitle: t('dashboard.organization.settings.pages.mcp.subtitle') },
  automations: {
    title: t('dashboard.organization.settings.tabs.automations', { defaultValue: 'Automations' }),
    subtitle: t('dashboard.organization.automations.webhooks_subtitle', { defaultValue: 'Connect external services with webhooks' }),
  },
  domains: {
    title: t('dashboard.organization.settings.pages.domains.title', { defaultValue: 'Custom Domains' }),
    subtitle: t('dashboard.organization.settings.pages.domains.subtitle', { defaultValue: 'Configure custom domains for your organization' }),
  },
  seo: { title: 'SEO', subtitle: t('dashboard.organization.settings.pages.seo.subtitle', { defaultValue: 'Manage search engine optimization settings' }) },
  sso: {
    title: t('dashboard.organization.settings.pages.sso.title', { defaultValue: 'Single Sign-On' }),
    subtitle: t('dashboard.organization.settings.pages.sso.subtitle', { defaultValue: 'Configure SSO for your organization' }),
  },
  lti: { title: t('lti.admin.page_title'), subtitle: t('lti.admin.page_subtitle') },
  xapi: { title: t('xapi.admin.page_title'), subtitle: t('xapi.admin.page_subtitle') },
})

// The header and tab bar live in a layout so switching tabs only swaps the
// body: the header stays mounted instead of flashing on every navigation.
export default function DevelopersLayout(props: { children: React.ReactNode; params: Promise<LayoutParams> }) {
  const { t } = useTranslation()
  const params = use(props.params)
  // null on /dash/developers itself, the subpage id below it.
  const segment = useSelectedLayoutSegment() ?? 'overview'
  // Pages whose feature this deployment does not ship are left out.
  const pages = developerPages(isFeatureAvailable)
  const currentId = pages.some((page) => page.id === segment) ? segment : 'overview'
  const current = headerCopy(t)[currentId]
  const { tabs, tabBarClass, tabsHiddenOnDesktop } = useSectionTabs(params.orgslug, pages, currentId)

  return (
    <div className="h-screen w-full bg-[#f8f8f8] grid grid-rows-[auto_1fr] grid-cols-1 overflow-hidden">
      <header className="px-4 sm:px-10 bg-white nice-shadow z-10 relative min-w-0">
        <div className="pt-4 sm:pt-6 flex flex-col gap-4">
          <Breadcrumbs
            items={[
              {
                label: t('dashboard.developers.breadcrumb', { defaultValue: 'Developers' }),
                href: '/dash/developers',
                icon: <Terminal size={14} />,
              },
            ]}
          />
          <div className="flex flex-wrap items-end justify-between gap-x-4 gap-y-3">
            <div className="min-w-0">
              <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-neutral-900 truncate">{current.title}</h1>
              <p className="mt-1 text-sm text-neutral-500">{current.subtitle}</p>
            </div>
            {/* The overview hero carries its own docs links; SEO has no docs page. */}
            {TAB_DOCS[currentId] && (
            <a
              href={TAB_DOCS[currentId]}
              target="_blank"
              rel="noopener noreferrer"
              className={buttonClass('secondary', 'md', 'max-sm:hidden')}
            >
              {t('dashboard.developers.docs_button')}
              <ArrowUpRight size={13} className="rtl:-scale-x-100" />
            </a>
            )}
          </div>
        </div>
        <DashTabBar className={tabBarClass} tabs={tabs} />
        {tabsHiddenOnDesktop && <div aria-hidden className="hidden h-4 lg:block" />}
      </header>
      <div className="min-w-0 overflow-y-auto overflow-x-hidden">
        <div className="px-4 sm:px-10 pt-6 pb-10">{props.children}</div>
      </div>
    </div>
  )
}
