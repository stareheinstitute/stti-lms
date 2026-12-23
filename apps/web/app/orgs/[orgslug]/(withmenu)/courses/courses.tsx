'use client'
import dynamic from 'next/dynamic'
// Admin-only and opened from a button: its form code (formik, yup, the upgrade
// modal) stays out of the catalog's first download.
const CreateCourseModal = dynamic(() => import('@components/Objects/Modals/Course/Create/CreateCourse'))
import Modal from '@components/Objects/StyledElements/Modal/Modal'
import React, { useState, useMemo, useEffect } from 'react'
import { useSearchParams } from 'next/navigation'
import GeneralWrapperStyled from '@components/Objects/StyledElements/Wrappers/GeneralWrapper'
import AuthenticatedClientElement from '@components/Security/AuthenticatedClientElement'
import CourseThumbnail from '@components/Objects/Thumbnails/CourseThumbnail'
import useAdminStatus from '@components/Hooks/useAdminStatus'
import { useTranslation } from 'react-i18next'
import { BookCopy, Search, Users, LogIn, Languages, Plus } from '@/lib/icons'
import { SearchInput, ToolbarSelect, buttonClass } from '@components/Dashboard/Shared/DashKit/DashKit'
import ResumeLearning from '@components/Objects/Courses/ResumeLearning/ResumeLearning'
import { useTrail } from '@/hooks/queries/useTrail'
import { resumableRuns } from '@/lib/courses/resumableRuns'
import Link from 'next/link'
import { getUriWithOrg } from '@services/config/config'
import FeatureGate from '@components/Dashboard/Shared/FeatureGate/FeatureGate'
import { useOrg } from '@components/Contexts/OrgContext'
import { useLHSession } from '@components/Contexts/LHSessionContext'
import { searchMatchesAny } from '@/lib/search/normalize'
import { getUserGroups, getUserGroupResources } from '@services/usergroups/usergroups'
import { useCourses } from '@/hooks/queries/useCourses'
import { useLHAnalytics, AnalyticsEvent } from '@services/analytics'
import CatalogPagination, { useCatalogPagination } from '@components/Objects/Catalog/CatalogPagination'
import ListShortcuts from '@components/Objects/Shortcuts/ListShortcuts'
import { asArray } from '@services/utils/ts/requests'
import { useContentLanguage } from '@/hooks/useContentLanguage'
import { courseLocales } from '@/lib/contentLanguage'
import { localeNativeName } from '@services/courses/translations'
import CategoryFilter from '@components/Objects/Courses/CategoryFilter'

const CATALOG_GRID = 'lh-t-grid grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4'

interface CourseProps {
  orgslug: string
}

function Courses(props: CourseProps) {
  const { t } = useTranslation()
  const orgslug = props.orgslug
  const searchParams = useSearchParams()
  const isCreatingCourse = searchParams.get('new') ? true : false
  const [newCourseModal, setNewCourseModal] = React.useState(isCreatingCourse)
  const { isAdmin: isUserAdmin } = useAdminStatus()
  const org = useOrg() as any
  const session = useLHSession() as any
  const access_token = session?.data?.tokens?.access_token
  const isAuthenticated = session?.status === 'authenticated'
  const { track } = useLHAnalytics('learner')
  // Names and descriptions in the learner's content language (published
  // translations), plus an optional "available in" language filter.
  const contentLang = useContentLanguage()
  const [languageFilter, setLanguageFilter] = useState('')
  const { data: coursesData, isLoading: coursesQueryLoading } = useCourses(orgslug, {
    lang: contentLang.lang || undefined,
    enabled: contentLang.ready,
  })
  const { data: languageCourses, isLoading: languageLoading } = useCourses(orgslug, {
    lang: contentLang.lang || undefined,
    language: languageFilter || undefined,
    enabled: contentLang.ready && !!languageFilter,
  })
  const coursesLoading = coursesQueryLoading || (!contentLang.ready && !coursesData)

  const baseCourses: any[] = useMemo(() => (Array.isArray(coursesData) ? coursesData : []), [coursesData])
  // Languages offered by the loaded courses (default + published translations).
  const languageOptions = useMemo(() => {
    const set = new Set<string>()
    for (const c of baseCourses) for (const l of courseLocales(c)) set.add(l)
    return Array.from(set).sort((a, b) => localeNativeName(a).localeCompare(localeNativeName(b)))
  }, [baseCourses])
  const hasLanguageChoice = languageOptions.length > 1 && baseCourses.some((c) => courseLocales(c).length > 1)
  const allCourses: any[] = useMemo(() => {
    if (!languageFilter) return baseCourses
    const list = Array.isArray(languageCourses) ? languageCourses : languageLoading ? baseCourses : []
    // The API filters with `language=`; keep only matching ones in case it doesn't.
    return list.filter((c: any) => courseLocales(c).includes(languageFilter))
  }, [languageFilter, languageCourses, languageLoading, baseCourses])

  // Usergroup filter, shown only when the org's plan actually includes
  // usergroups (a standard+ feature per the backend), via resolved features.
  const usergroupsAvailable = org?.config?.config?.resolved_features?.usergroups?.enabled ?? false
  const [usergroups, setUsergroups] = useState<any[]>([])
  const [selectedUsergroupId, setSelectedUsergroupId] = useState<string>(() => {
    if (typeof window !== 'undefined') {
      return localStorage.getItem('lh_course_usergroup_filter') || ''
    }
    return ''
  })
  const [usergroupResourceUuids, setUsergroupResourceUuids] = useState<Set<string> | null>(null)

  // Fetch usergroups
  useEffect(() => {
    if (!usergroupsAvailable || !access_token || !org?.id) return
    getUserGroups(org?.id, access_token)
      .then((res: any) => {
        const list = asArray(res)
        setUsergroups(list)
        if (selectedUsergroupId && !list.some((ug: any) => String(ug.id) === selectedUsergroupId)) {
          setSelectedUsergroupId('')
          localStorage.removeItem('lh_course_usergroup_filter')
        }
      })
      .catch(() => setUsergroups([]))
  }, [usergroupsAvailable, access_token, org?.id])

  // Fetch resource UUIDs for selected usergroup
  useEffect(() => {
    if (!selectedUsergroupId || !access_token || !org?.id) {
      setUsergroupResourceUuids(null)
      return
    }
    getUserGroupResources(selectedUsergroupId, org?.id, access_token)
      .then((res: any) => {
        const uuids = asArray(res)
        setUsergroupResourceUuids(new Set(uuids))
      })
      .catch(() => setUsergroupResourceUuids(null))
  }, [selectedUsergroupId, access_token, org?.id])

  const handleUsergroupChange = (value: string) => {
    setSelectedUsergroupId(value)
    if (value) {
      localStorage.setItem('lh_course_usergroup_filter', value)
    } else {
      localStorage.removeItem('lh_course_usergroup_filter')
    }
  }

  const { data: trail } = useTrail(org?.id)
  const runs = useMemo(() => resumableRuns(trail), [trail])
  const progressByCourse = useMemo(() => new Map(runs.map((r) => [r.courseUuid, r])), [runs])

  const [categoryCourses, setCategoryCourses] = useState<Set<string> | null>(null)

  // Search state
  const [searchQuery, setSearchQuery] = useState('')

  // Filter courses based on search and usergroup
  const filteredCourses = useMemo(() => {
    let courses = allCourses

    // Usergroup filter
    if (usergroupResourceUuids) {
      courses = courses.filter((course: any) => usergroupResourceUuids.has(course.course_uuid))
    }

    if (categoryCourses) {
      courses = courses.filter((course: any) => categoryCourses.has(course.course_uuid))
    }

    // Search filter
    if (searchQuery.trim()) {
      courses = courses.filter((course: any) =>
        searchMatchesAny([course.name, course.description, course.tags], searchQuery)
      )
    }

    return courses
  }, [allCourses, searchQuery, usergroupResourceUuids, categoryCourses])

  // Track non-empty searches (debounced so we don't fire on every keystroke)
  useEffect(() => {
    const query = searchQuery.trim()
    if (!query) return
    const timer = setTimeout(() => {
      track(AnalyticsEvent.CourseSearched, {
        results_count: filteredCourses.length,
        total_courses: allCourses.length,
      })
      track(AnalyticsEvent.SearchQuery, {
        query,
        results_count: filteredCourses.length,
        surface: 'course_catalog',
      })
    }, 500)
    return () => clearTimeout(timer)
  }, [searchQuery, filteredCourses.length, allCourses.length, track])

  const {
    currentPage,
    totalPages,
    paginatedItems: paginatedCourses,
    pageNumbers,
    goToPage,
    resetPage,
  } = useCatalogPagination(filteredCourses)

  // Reset to page 1 when search or filter changes
  React.useEffect(() => {
    resetPage()
  }, [searchQuery, selectedUsergroupId, languageFilter, categoryCourses, resetPage])

  // Someone searching or filtering is looking for a course, not resuming one.
  const isNarrowing = !!searchQuery.trim() || !!languageFilter || !!usergroupResourceUuids || !!categoryCourses
  const showResume = !isNarrowing && runs.length > 0

  async function closeNewCourseModal() {
    setNewCourseModal(false)
  }

  if (coursesLoading && !coursesData) {
    return (
      <GeneralWrapperStyled>
        <div className="animate-pulse pt-2" aria-busy="true">
          <div className="flex items-center justify-between gap-4">
            <div className="h-8 w-40 rounded-lg bg-neutral-100" />
            <div className="h-9 w-full max-w-72 rounded-xl bg-neutral-100" />
          </div>
          <div className={`mt-8 ${CATALOG_GRID}`}>
            {Array.from({ length: 6 }).map((_, i) => (
              <div key={i} className="overflow-hidden rounded-2xl bg-white nice-shadow">
                <div className="aspect-video bg-neutral-100" />
                <div className="space-y-2 p-4">
                  <div className="h-4 w-3/4 rounded bg-neutral-100" />
                  <div className="h-3 w-1/2 rounded bg-neutral-100" />
                </div>
              </div>
            ))}
          </div>
        </div>
      </GeneralWrapperStyled>
    )
  }

  return (
    <FeatureGate feature="courses" orgslug={orgslug} context="public">
    <div className="w-full">
      <GeneralWrapperStyled>
        <ListShortcuts
          onNextPage={() => goToPage(currentPage + 1)}
          onPrevPage={() => goToPage(currentPage - 1)}
          hasNextPage={currentPage < totalPages}
          hasPrevPage={currentPage > 1}
        />
        <div className="flex flex-col gap-10 pt-2 pb-10">
          <header className="flex flex-wrap items-center justify-between gap-x-6 gap-y-4">
            <h1 className="text-3xl font-bold tracking-tight text-neutral-900">{t('courses.courses')}</h1>
            <div className="flex w-full items-center gap-2 sm:w-auto">
              {baseCourses.length > 0 && (
                <SearchInput
                  value={searchQuery}
                  onChange={setSearchQuery}
                  placeholder={t('courses.search_courses')}
                  className="sm:w-80 sm:flex-none"
                />
              )}
              <AuthenticatedClientElement
                checkMethod="roles"
                action="create"
                ressourceType="courses"
                orgId={org?.id}
              >
                <Modal
                  isDialogOpen={newCourseModal}
                  onOpenChange={setNewCourseModal}
                  minHeight="md"
                  minWidth="lg"
                  dialogContent={
                    <CreateCourseModal
                      closeModal={closeNewCourseModal}
                      orgslug={orgslug}
                    />
                  }
                  dialogTitle={t('courses.create_course')}
                  dialogDescription={t('courses.create_new_course')}
                  dialogTrigger={
                    <button type="button" className={buttonClass('secondary', 'md', 'shrink-0')}>
                      <Plus size={15} />
                      {t('courses.new_course')}
                    </button>
                  }
                />
              </AuthenticatedClientElement>
            </div>
          </header>

          {showResume && (
            <ResumeLearning runs={runs} trail={trail} orgslug={orgslug} orgUuid={org?.org_uuid} catalog={baseCourses} />
          )}

          {baseCourses.length === 0 ? (
            <EmptyCatalog
              orgslug={orgslug}
              orgId={org?.id}
              isAuthenticated={isAuthenticated}
              isAdmin={!!isUserAdmin}
              onCreate={() => setNewCourseModal(true)}
            />
          ) : (
            <section aria-labelledby="catalog-heading">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h2 id="catalog-heading" className="text-lg font-semibold text-neutral-900">
                  {searchQuery.trim()
                    ? t('courses.search_results', { count: filteredCourses.length, query: searchQuery })
                    : t('courses.usergroup_filter.all_courses')}
                </h2>
                <div className="flex flex-wrap items-center gap-2">
                  {/* Language filter: only when some course has another language. */}
                  {hasLanguageChoice && (
                    <div data-testid="course-language-filter">
                      <ToolbarSelect
                        value={languageFilter}
                        onChange={setLanguageFilter}
                        ariaLabel={t('courses.i18n.language_filter', 'Language')}
                        icon={<Languages size={14} />}
                        options={[
                          { value: '', label: t('courses.i18n.all_languages', 'All languages') },
                          ...languageOptions.map((locale) => ({ value: locale, label: localeNativeName(locale) })),
                        ]}
                      />
                    </div>
                  )}
                  {usergroupsAvailable && usergroups.length > 0 && (
                    <ToolbarSelect
                      value={selectedUsergroupId}
                      onChange={handleUsergroupChange}
                      ariaLabel={t('courses.usergroup_filter.info_title')}
                      icon={<Users size={14} />}
                      options={[
                        { value: '', label: t('courses.usergroup_filter.all_courses') },
                        ...usergroups.map((ug: any) => ({ value: String(ug.id), label: ug.name })),
                      ]}
                    />
                  )}
                </div>
              </div>

              <div className="mt-3 empty:hidden">
                <CategoryFilter orgId={org?.id} orgslug={orgslug} onChange={setCategoryCourses} />
              </div>

              {filteredCourses.length === 0 ? (
                <div className="mt-4 rounded-2xl bg-white nice-shadow px-4 py-14 text-center">
                  <Search size={28} className="mx-auto text-neutral-300" />
                  <p className="mt-3 text-base font-semibold text-neutral-900">{t('courses.no_search_results')}</p>
                  <p className="mt-1 text-sm text-neutral-500">{t('courses.try_different_search')}</p>
                </div>
              ) : (
                <div className={`mt-4 ${CATALOG_GRID}`}>
                  {paginatedCourses.map((course: any, index: number) => (
                    <CourseThumbnail
                      key={course.course_uuid}
                      course={course}
                      orgslug={orgslug}
                      isPriority={currentPage === 1 && index < 3 && !showResume}
                      progress={progressByCourse.get(course.course_uuid)}
                    />
                  ))}
                </div>
              )}

              <CatalogPagination
                currentPage={currentPage}
                totalPages={totalPages}
                pageNumbers={pageNumbers}
                onPageChange={goToPage}
                previousLabel={t('pagination.previous')}
                nextLabel={t('pagination.next')}
                className="mt-10"
              />
            </section>
          )}
        </div>
      </GeneralWrapperStyled>
    </div>
    </FeatureGate>
  )
}

/**
 * No courses to list. An anonymous visitor sees an empty list whenever the org
 * has no PUBLIC courses (the API filters the others out rather than erroring),
 * so they are asked to sign in instead of being told the academy is empty.
 */
function EmptyCatalog({
  orgslug,
  orgId,
  isAuthenticated,
  isAdmin,
  onCreate,
}: {
  orgslug: string
  orgId: number
  isAuthenticated: boolean
  isAdmin: boolean
  onCreate: () => void
}) {
  const { t } = useTranslation()
  return (
    <div className="rounded-2xl bg-white nice-shadow px-4 py-16 text-center">
      {isAuthenticated ? (
        <BookCopy size={32} className="mx-auto text-neutral-300" />
      ) : (
        <LogIn data-dir-flip="" size={32} className="mx-auto text-neutral-300" />
      )}
      <h2 className="mt-4 text-lg font-semibold text-neutral-900">
        {isAuthenticated ? t('courses.no_courses') : t('courses.sign_in_to_see_courses', 'Log in to see your courses')}
      </h2>
      <p className="mx-auto mt-1 max-w-sm text-sm text-neutral-500">
        {!isAuthenticated
          ? t('courses.sign_in_to_see_courses_description', 'Courses in this academy may only be visible once you are signed in.')
          : isAdmin
            ? t('courses.create_courses_placeholder')
            : t('courses.no_courses_available')}
      </p>
      {!isAuthenticated && (
        <Link href={getUriWithOrg(orgslug, '/login')} className={buttonClass('primary', 'md', 'mt-5')}>
          <LogIn data-dir-flip="" size={15} />
          {t('auth.sign_in', 'Sign in')}
        </Link>
      )}
      {isAuthenticated && isAdmin && (
        <AuthenticatedClientElement action="create" ressourceType="courses" checkMethod="roles" orgId={orgId}>
          <button type="button" onClick={onCreate} className={buttonClass('primary', 'md', 'mt-5')}>
            <Plus size={15} />
            {t('courses.new_course')}
          </button>
        </AuthenticatedClientElement>
      )}
    </div>
  )
}

export default Courses
