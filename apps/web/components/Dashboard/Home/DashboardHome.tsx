'use client'
/**
 * The dashboard home. Its job is to show a staff member what is waiting and
 * let them clear it: that list holds the page, with counts above it and recent
 * courses and the website beside it.
 */
import React from 'react'
import Link from 'next/link'
import { GearSix, House, Plus, Users } from '@/lib/icons'
import { useTranslation } from 'react-i18next'
import { useLHSession } from '@components/Contexts/LHSessionContext'
import { useOrg } from '@components/Contexts/OrgContext'
import AdminAuthorization from '@components/Security/AdminAuthorization'
import { BTN_GHOST, BTN_PRIMARY, DashPage, DashPageHeader } from '@/design'
import OnboardingHomeCard from '@components/Dashboard/Onboarding/OnboardingHomeCard'
import WelcomeTourCard from '@components/Dashboard/Onboarding/WelcomeTourCard'
import FirstCourseHero from '@components/Dashboard/Onboarding/FirstCourseHero'
import { useHomeCourses } from './homeData'
import ContentOverview from './ContentOverview'
import InstituteOverview from './InstituteOverview'
import WaitingPanel from './WaitingPanel'
import RecentCourses from './RecentCourses'
import WebsiteCard from './WebsiteCard'

/** The first name's first word; never a username with digits (accounts made on
    the platform page get a generated one). */
function useGreetingName(): string {
  const session = useLHSession() as any
  const user = session?.data?.user
  const firstName = String(user?.first_name || '').trim().split(/\s+/)[0]
  const handle = String(user?.username || '')
  return firstName || (/^[\p{L}]+$/u.test(handle) ? handle : '')
}

export default function DashboardHome() {
  const { t } = useTranslation()
  const org = useOrg() as any
  const name = useGreetingName()
  // Until the school has a course, that is the one thing the page asks for:
  // members and settings step back from the header.
  const { data: courses } = useHomeCourses()
  const firstRun = Array.isArray(courses) && courses.length === 0

  return (
    <DashPage>
      <DashPageHeader
        breadcrumbs={[{ label: t('common.home'), href: '/dash', icon: <House size={14} /> }]}
        title={
          <span dir="auto">
            {t('dashboard.home.welcome_back')}
            {name ? `, ${name}` : ''}
          </span>
        }
        subtitle={org?.name ? <span dir="auto">{org.name}</span> : undefined}
        actions={
          <>
            {!firstRun && (
              <>
                <Link href="/dash/users/settings/users" className={BTN_GHOST}>
                  <Users size={16} />
                  {t('dashboard.home.members')}
                </Link>
                <Link href="/dash/org/settings/overview" className={BTN_GHOST}>
                  <GearSix size={16} />
                  {t('dashboard.home.settings')}
                </Link>
              </>
            )}
            <Link href="/dash/courses?new=true" className={BTN_PRIMARY}>
              <Plus size={16} />
              {t('dashboard.home.create_course')}
            </Link>
          </>
        }
      />
      <AdminAuthorization authorizationMode="component">
        <div className="flex flex-col gap-5">
          {/* A school still being set up: the first course leads, then the
              welcome tour and the setup steps. All three leave when done. */}
          <FirstCourseHero />
          <WelcomeTourCard />
          <OnboardingHomeCard />

          <ContentOverview />
          <InstituteOverview />

          <div className="grid grid-cols-1 items-start gap-5 lg:grid-cols-3">
            <div className="min-w-0 lg:col-span-2">
              <WaitingPanel />
            </div>
            <div className="flex min-w-0 flex-col gap-5">
              <RecentCourses />
              <WebsiteCard />
            </div>
          </div>
        </div>
      </AdminAuthorization>
    </DashPage>
  )
}
