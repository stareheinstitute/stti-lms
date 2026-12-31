'use client'
import Link from 'next/link'
import { getUriWithOrg } from '@services/config/config'
import {
  Lock,
  CheckCircle as PhCheckCircle,
  CircleNotch,
  PencilSimple,
} from '@/lib/icons'
import DripGate from '@components/Objects/Courses/DripGate'
import { markActivityAsComplete, unmarkActivityAsComplete } from '@services/courses/activity'
import { usePathname, useRouter } from 'next/navigation'
import AuthenticatedClientElement from '@components/Security/AuthenticatedClientElement'
import { getActivityHlsThumbnailsUrl, getCourseThumbnailMediaDirectory, hasMediaIds } from '@services/media/media'
import './theater.css'
import { useOrg, useOrgMembership } from '@components/Contexts/OrgContext'
import { CourseProvider } from '@components/Contexts/CourseContext'
import { useLHSession } from '@components/Contexts/LHSessionContext'
import { useShortcut } from '@/lib/shortcuts/ShortcutsContext'
import { Keys } from '@components/Objects/Shortcuts/Kbd'
import React, { useEffect, useRef, useMemo, Suspense } from 'react'
import { preconnect } from 'react-dom'
import { getAssignmentFromActivityUUID } from '@services/courses/assignments'
import { AssignmentProvider } from '@components/Contexts/Assignments/AssignmentContext'
import { AssignmentsTaskProvider } from '@components/Contexts/Assignments/AssignmentsTaskContext'
import AssignmentSubmissionProvider from '@components/Contexts/Assignments/AssignmentSubmissionContext'
import { AssignmentDirtyTasksProvider } from '@components/Contexts/Assignments/AssignmentDirtyTasksContext'
import toast from 'react-hot-toast'
import { useQueryClient } from '@tanstack/react-query'
import { queryKeys } from '@/lib/query/keys'
import { useTrail } from '@/hooks/queries/useTrail'
import { useCourseMeta } from '@/hooks/queries/useCourses'
import { activityQueryOptions, useActivity } from '@/hooks/queries/useActivity'
import { useContentLanguage } from '@/hooks/useContentLanguage'
import { ContentLanguageSwitcher, TranslationFallbackNotice, contentLangProps } from '@components/Objects/Courses/ContentLanguage/ContentLanguage'
import { courseDefaultLocale, servedLocale, showsTranslationFallback } from '@/lib/contentLanguage'
import { prefetchRouteFull } from '@/lib/navigation/prefetchRoute'
import CourseAccessError from '@components/Objects/Courses/CourseAccessError/CourseAccessError'
import { useMediaQuery } from 'usehooks-ts'
import { useContributorStatus } from '../../../../../../../../hooks/useContributorStatus'
import ActivityChapterDropdown from '@components/Pages/Activity/ActivityChapterDropdown'
import ActivityShareDropdown from '@components/Pages/Activity/ActivityShareDropdown'
import { ActivityNavBar, NavDivider, NavProgressHint, NavStepButton, navControlClass } from '@components/Pages/Activity/ActivityNavBar'
import AssignmentTools from '@components/Objects/Activities/Assignment/AssignmentTools'
import MobileActivityBar from '@components/Pages/Activity/MobileActivityBar'
import CourseEndView from '@components/Pages/Activity/CourseEndView'
import { useFullscreen } from '@components/Pages/Activity/useFullscreen'
import { PracticePopupProvider } from '@components/Objects/Activities/Practice/PracticePopup'
import { ReaderTopBar, useChromeIdle, useLessonSwipe } from './ReaderChrome'
import { buttonClass, Chip } from '@components/Dashboard/Shared/DashKit/DashKit'
import { useRequiredWork } from '@components/Hooks/useRequiredWork'
import { requirementOf } from '@/lib/assessment/requirements'
import GeneralWrapperStyled from '@components/Objects/StyledElements/Wrappers/GeneralWrapper'
import { useTranslation } from 'react-i18next'
import { useDirection } from '@hooks/useDirection'
import { useLHAnalytics, AnalyticsEvent } from '@services/analytics'
import { willCompleteCourse } from '@/lib/courses/completion'
import NotesButton from '@components/Objects/Activities/Notes/NotesButton'
import NotesHost from '@components/Objects/Activities/Notes/NotesHost'

// Heavy parts load on demand, but each can be started early (lazyPreload):
// the lesson preloads the one it is about to show while its data loads, so
// nothing suspends after the page has painted.
import { coursePath } from '@/lib/seo/paths'
import { lazyPreload } from '@/lib/lazyPreload'
// A tiny context provider around the whole page: loaded with it, never lazily
// (as a lazy boundary it swapped the loaded page for a spinner).
import AIChatBotProvider from '@components/Contexts/AI/AIChatBotContext'
const Canva = lazyPreload(() => import('@components/Objects/Activities/DynamicCanva/DynamicCanva'))
const loadVideoActivity = () => import('@components/Objects/Activities/Video/Video')
const VideoActivity = lazyPreload(loadVideoActivity)
const DocumentPdfActivity = lazyPreload(() => import('@components/Objects/Activities/DocumentPdf/DocumentPdf'))
const AssignmentStudentActivity = lazyPreload(() => import('@components/Objects/Activities/Assignment/AssignmentStudentActivity'))
const loadAIActivityAsk = () => import('@components/Objects/Activities/AI/AIActivityAsk')
const AIActivityAsk = lazyPreload(loadAIActivityAsk)
const AISidePanelContentWrapper = lazyPreload(() => loadAIActivityAsk().then(mod => ({ default: mod.AISidePanelContentWrapper })))
const AISidePanelInline = lazyPreload(() => loadAIActivityAsk().then(mod => ({ default: mod.AISidePanelInline })))
const MarkdownActivity = lazyPreload(() => import('@components/Objects/Activities/Markdown/MarkdownActivity'))
const EmbedActivity = lazyPreload(() => import('@components/Objects/Activities/Embed/EmbedActivity'))
const ResourceActivity = lazyPreload(() => import('@components/Objects/Activities/Resource/ResourceActivity'))
const UnavailableActivity = lazyPreload(() => import('@components/Objects/Activities/Unavailable/UnavailableActivity'))

// Every lesson renders the AI panel wrapper around its whole page: fetch its
// code with this page's code instead of after the course has loaded.
if (typeof window !== 'undefined') {
  void AISidePanelContentWrapper.preload().catch(() => {})
  void AIActivityAsk.preload().catch(() => {})
  void AISidePanelInline.preload().catch(() => {})
}

/** The chunk an activity of this type renders, started ahead of its data. */
function preloadActivityChunk(type?: string, subType?: string) {
  const preload = (() => {
    switch (type) {
      case 'TYPE_DYNAMIC':
        if (subType === 'SUBTYPE_DYNAMIC_MARKDOWN') return MarkdownActivity.preload
        if (subType === 'SUBTYPE_DYNAMIC_EMBED') return EmbedActivity.preload
        if (subType === 'SUBTYPE_DYNAMIC_RESOURCE') return ResourceActivity.preload
        return Canva.preload
      case 'TYPE_VIDEO':
        return VideoActivity.preload
      case 'TYPE_DOCUMENT':
        return DocumentPdfActivity.preload
      case 'TYPE_ASSIGNMENT':
        return AssignmentStudentActivity.preload
      case 'TYPE_SCORM':
      case 'TYPE_LIVE_SESSION':
      case 'TYPE_PLAY':
        return UnavailableActivity.preload
      default:
        return null
    }
  })()
  if (preload) void preload().catch(() => {})
}

// In-card placeholder while an activity's code arrives: the same lines as the
// content skeleton, so the card never shows a spinner on white in between.
const LoadingFallback = () => (
  <div className="animate-pulse space-y-4" aria-busy="true" style={{ minHeight: '360px' }}>
    <div className="h-7 bg-gray-100 rounded w-2/5 mb-2" />
    <div className="h-4 bg-gray-100 rounded w-full" />
    <div className="h-4 bg-gray-100 rounded w-[92%]" />
    <div className="h-4 bg-gray-100 rounded w-full" />
    <div className="h-4 bg-gray-100 rounded w-[86%]" />
    <div className="h-5 bg-gray-100 rounded w-1/3 mt-6" />
    <div className="h-4 bg-gray-100 rounded w-full" />
    <div className="h-4 bg-gray-100 rounded w-[96%]" />
  </div>
);

/**
 * The activity's box: a theater-sized stage for video, the bare page for
 * lessons (the text sets its own reading width), a card for documents.
 * Phones run cards edge to edge.
 */
function stageClass(type?: string): string {
  const card = 'bg-white rounded-2xl nice-shadow max-sm:-mx-4 max-sm:w-auto max-sm:rounded-none max-sm:shadow-none max-sm:border-y max-sm:border-black/[0.05]'
  switch (type) {
    case 'TYPE_VIDEO':
      return 'lh-reader-stage-video max-sm:-mx-4 max-sm:w-auto'
    case 'TYPE_DOCUMENT':
      return `max-w-6xl px-3 py-4 sm:p-6 ${card}`
    case 'TYPE_SCORM':
      return `max-w-7xl overflow-hidden ${card}`
    case 'TYPE_LIVE_SESSION':
      return 'max-w-5xl'
    default:
      return 'max-w-4xl'
  }
}

/** The player's frame while its code loads: 16:9, dark, a resting play badge. */
function VideoPlayerSkeleton() {
  return (
    <div className="relative aspect-video w-full overflow-hidden rounded-[20px] bg-[#0d0d0e] ring-1 ring-white/[0.06] max-sm:rounded-none max-sm:ring-0">
      <div className="absolute inset-0 animate-pulse bg-gradient-to-br from-white/[0.04] via-transparent to-white/[0.03] motion-reduce:animate-none" />
      <div className="absolute inset-0 flex items-center justify-center">
        <div className="size-16 rounded-full bg-white/[0.08] ring-1 ring-white/10 sm:size-20" />
      </div>
      <div className="absolute inset-x-4 bottom-4 h-1 rounded-full bg-white/[0.08] sm:inset-x-6 sm:bottom-6" />
    </div>
  )
}

function ActivityContentSkeleton({ activityType }: { activityType?: string }) {
  const isVideo = activityType === 'TYPE_VIDEO' || activityType === 'TYPE_SCORM'
  const isDocument = activityType === 'TYPE_DOCUMENT'

  if (activityType === 'TYPE_VIDEO') {
    // Same box as the loaded page: a 16:9 player on the dark stage.
    return (
      <div className="lh-reader-stage-video mx-auto w-full max-sm:-mx-4 max-sm:w-auto">
        <VideoPlayerSkeleton />
      </div>
    )
  }

  if (isVideo) {
    return (
      <div className="rounded-lg overflow-hidden relative bg-zinc-900 animate-pulse" style={{ minHeight: '420px' }}>
        <div className="absolute inset-0 flex items-center justify-center">
          <div className="w-20 h-20 rounded-full bg-white/10 flex items-center justify-center">
            <div className="ms-1 w-0 h-0 border-t-[12px] border-t-transparent border-b-[12px] border-b-transparent border-s-[18px] border-s-white/25" />
          </div>
        </div>
      </div>
    )
  }

  if (isDocument) {
    return (
      <div className="bg-white nice-shadow rounded-lg p-3 sm:p-7 animate-pulse space-y-3" style={{ minHeight: '520px' }}>
        <div className="h-4 bg-gray-100 rounded w-full" />
        <div className="h-4 bg-gray-100 rounded w-[94%]" />
        <div className="h-4 bg-gray-100 rounded w-[88%]" />
        <div className="rounded bg-gray-100 h-[320px] mt-4" />
        <div className="h-4 bg-gray-100 rounded w-full mt-4" />
        <div className="h-4 bg-gray-100 rounded w-[91%]" />
        <div className="h-4 bg-gray-100 rounded w-[82%]" />
      </div>
    )
  }

  return (
    <div className="mx-auto w-full max-w-[44rem]">
      <LoadingFallback />
    </div>
  )
}

/**
 * The lesson page before its course has loaded. Also the fallback of the
 * page-wide Suspense boundary, so a late chunk keeps this skeleton on screen
 * instead of swapping it for a blank page or a spinner.
 */
function ActivityPageSkeleton() {
  return (
    <div className="min-h-dvh bg-white">
      <div className="h-14 border-b border-neutral-100" />
      <div className="mx-auto w-full max-w-[44rem] px-4 pt-8">
        <LoadingFallback />
      </div>
    </div>
  )
}

/** The lesson's name at the top of the reading column, with its chapter. */
function LessonHeading({
  name, chapterName, lang, requirement,
}: { name: string; chapterName?: string; lang?: string; requirement?: { handedIn: boolean; practice: boolean } }) {
  const { t } = useTranslation()
  return (
    <header className="mx-auto mb-6 w-full max-w-[44rem] sm:mb-8">
      <h1 className="text-balance text-start text-[28px] font-bold leading-[1.15] tracking-tight text-neutral-950 sm:text-[36px]">
        <span lang={lang} dir="auto">{name}</span>
      </h1>
      {chapterName && <p className="mt-2 text-sm text-neutral-500" dir="auto">{chapterName}</p>}
      {requirement && (
        <div className="mt-3 flex flex-wrap gap-2">
          <Chip tone={requirement.handedIn ? 'emerald' : 'amber'}>
            {requirement.handedIn ? t('course.required.handed_in', 'Handed in') : t('course.required.required', 'Required')}
          </Chip>
          {requirement.practice && <Chip>{t('course.required.practice', 'Practice')}</Chip>}
        </div>
      )}
    </header>
  )
}

interface ActivityClientProps {
  activityid: string
  courseuuid: string
  orgslug: string
  activity: any | null
  course: any | null
}

interface ActivityActionsProps {
  activity: any
  activityid: string
  course: any
  orgslug: string
  assignment: any
  trailData?: any
  /** Dark styling, for the video theater band. */
  dark?: boolean
  /** Phone activity bar presentation. */
  compact?: boolean
}

// Custom hook for activity position
function useActivityPosition(course: any, activityId: string) {
  return useMemo(() => {
    if (!course?.chapters) return { allActivities: [], currentIndex: -1 };

    let allActivities: any[] = [];
    let currentIndex = -1;

    course.chapters.forEach((chapter: any) => {
      chapter.activities.forEach((activity: any) => {
        const cleanActivityUuid = activity.activity_uuid?.replace('activity_', '');
        allActivities.push({
          ...activity,
          cleanUuid: cleanActivityUuid,
          chapterName: chapter.name
        });

        if (cleanActivityUuid === activityId.replace('activity_', '')) {
          currentIndex = allActivities.length - 1;
        }
      });
    });

    return { allActivities, currentIndex };
  }, [course, activityId]);
}

function ActivityActions({ activity, activityid, course, orgslug, assignment, trailData, dark = false, compact = false }: ActivityActionsProps) {

  const { t: _t } = useTranslation();
  const _org = useOrg() as any;
  const session = useLHSession() as any;
  const _access_token = session?.data?.tokens?.access_token;


  return (
    <div className={`lh-nav-center flex items-center gap-2 empty:hidden ${compact ? 'w-full min-w-0' : ''}`}>
      {activity && activity.published == true && activity.content.paid_access != false && (
        <AuthenticatedClientElement checkMethod="authentication">
          {activity.activity_type != 'TYPE_ASSIGNMENT' && (
            <>
              <MarkStatus
                activity={activity}
                activityid={activityid}
                course={course}
                orgslug={orgslug}
                trailData={trailData}
                dark={dark}
                compact={compact}
              />
            </>
          )}
          {activity.activity_type == 'TYPE_ASSIGNMENT' && (
            <>
              <AssignmentSubmissionProvider assignment_uuid={assignment?.assignment_uuid}>
                <AssignmentTools
                  assignment={assignment}
                  activity={activity}
                  activityid={activityid}
                  course={course}
                  orgslug={orgslug}
                  dark={dark}
                  compact={compact}
                />
              </AssignmentSubmissionProvider>
            </>
          )}
        </AuthenticatedClientElement>
      )}
    </div>
  );
}

function ActivityClient(props: ActivityClientProps) {
  const { t } = useTranslation()
  // Slide offsets are physical pixels; flip their sign in RTL.
  const { isRTL } = useDirection()
  const activityid = props.activityid

  const courseuuid = props.courseuuid
  const orgslug = props.orgslug
  const org = useOrg() as any

  // Content language (?lang=, remembered choice, UI, browser): course names
  // and the activity come in the first published translation, else the original.
  const contentLang = useContentLanguage()
  const langOpts = { lang: contentLang.lang || undefined, enabled: contentLang.ready }
  const { data: course, isLoading: courseQueryLoading, error: courseError } = useCourseMeta(courseuuid, langOpts)
  const requiredWork = useRequiredWork(courseuuid)
  // "end" is the course-end screen, not an activity: asking the API for it
  // only ever answered 404 (useActivity skips an empty uuid).
  const { data: activity, isLoading: activityQueryLoading } = useActivity(activityid === 'end' ? '' : activityid, langOpts)
  const courseLoading = courseQueryLoading || (!contentLang.ready && !course)
  const activityLoading = activityQueryLoading || (!contentLang.ready && !activity && activityid !== 'end')
  const courseContentLang = course?.locale || course?.default_locale ? servedLocale(course) : undefined
  // lang/dir for the activity content: the language it is actually in (the
  // original when its translation isn't published). Without it, content in a
  // right-to-left interface inherits the page direction.
  const activityContentLocale = activity?.locale || (activity?.translation_fallback && course ? courseDefaultLocale(course) : courseContentLang)
  const activityContentAttrs = activityContentLocale ? contentLangProps(activityContentLocale) : {}
  const fallbackNotice = showsTranslationFallback(activity, course)
  const session = useLHSession() as any;
  const pathname = usePathname()
  const access_token = session?.data?.tokens?.access_token;
  const [assignment, setAssignment] = React.useState(null) as any;
  // The course-end screen is not a lesson: no reader chrome there.
  const isLesson = activityid !== 'end'
  const isPhone = useMediaQuery('(max-width: 767px)');
  const fullscreen = useFullscreen()
  const { contributorStatus } = useContributorStatus(courseuuid);
  const router = useRouter();

  const { track } = useLHAnalytics('learner')
  const activityStartTime = useRef(Date.now())

  // Track activity view on mount, time_on_activity on unmount
  const activityUuidForTracking = activity?.activity_uuid
  const courseUuidForTracking = course?.course_uuid
  const activityTypeForTracking = activity?.activity_type
  useEffect(() => {
    if (activityUuidForTracking && courseUuidForTracking) {
      activityStartTime.current = Date.now()
      track(AnalyticsEvent.ActivityViewed, {
        activity_uuid: activityUuidForTracking,
        course_uuid: courseUuidForTracking,
        activity_type: activityTypeForTracking,
      })
    }
    return () => {
      if (activityUuidForTracking && courseUuidForTracking) {
        const seconds = Math.round((Date.now() - activityStartTime.current) / 1000)
        if (seconds > 0) {
          track(AnalyticsEvent.TimeOnActivity, {
            activity_uuid: activityUuidForTracking,
            course_uuid: courseUuidForTracking,
            activity_type: activityTypeForTracking,
            seconds_spent: seconds,
          })
        }
      }
    }
  }, [activityid, activityUuidForTracking, courseUuidForTracking, activityTypeForTracking, track])

  const _queryClient = useQueryClient()

  // Fetch trail data; shares cache key with course page trail query
  const { data: trailData } = useTrail(org?.id)

  // Memoize activity position calculation
  const { allActivities, currentIndex } = useActivityPosition(course, activityid);
  
  // Get previous and next activities
  const prevActivity = currentIndex > 0 ? allActivities[currentIndex - 1] : null;
  const nextActivity = currentIndex < allActivities.length - 1 ? allActivities[currentIndex + 1] : null;

  // Previous / next are one click (or j / k) away: warm both pages and their
  // activity data, so stepping through a course never waits on the network.
  // The activity page's payload holds no data, so a full prefetch can't go
  // stale; the activity itself goes through React Query like any other read.
  const prevUuid: string | undefined = prevActivity?.cleanUuid
  const nextUuid: string | undefined = nextActivity?.cleanUuid
  const courseCleanUuid: string | undefined = course?.course_uuid?.replace('course_', '')
  useEffect(() => {
    if (!courseCleanUuid) return
    for (const uuid of [nextUuid, prevUuid]) {
      if (!uuid) continue
      prefetchRouteFull(router, getUriWithOrg(orgslug, '') + `/course/${courseCleanUuid}/activity/${uuid}`)
      _queryClient.prefetchQuery(activityQueryOptions(uuid, access_token, contentLang.lang || undefined))
    }
  }, [courseCleanUuid, nextUuid, prevUuid, orgslug, access_token, router, _queryClient, contentLang.lang])

  // Memoize activity content
  const activityContent = useMemo(() => {
    if (!activity || !activity.published || activity.content.paid_access === false) {
      return null;
    }

    switch (activity.activity_type) {
      case 'TYPE_DYNAMIC':
        if (activity.activity_sub_type === 'SUBTYPE_DYNAMIC_MARKDOWN') {
          return (
            <Suspense fallback={<LoadingFallback />}>
              <MarkdownActivity activity={activity} />
            </Suspense>
          );
        }
        if (activity.activity_sub_type === 'SUBTYPE_DYNAMIC_EMBED') {
          return (
            <Suspense fallback={<LoadingFallback />}>
              <EmbedActivity activity={activity} />
            </Suspense>
          );
        }
        if (activity.activity_sub_type === 'SUBTYPE_DYNAMIC_RESOURCE') {
          return (
            <Suspense fallback={<LoadingFallback />}>
              <ResourceActivity activity={activity} orgslug={orgslug} />
            </Suspense>
          );
        }
        return (
          <Suspense fallback={<LoadingFallback />}>
            <Canva content={activity.content} activity={activity} courseUuid={course?.course_uuid} orgUuid={org?.org_uuid} contributions />
          </Suspense>
        );
      case 'TYPE_VIDEO':
        return (
          <Suspense fallback={<VideoPlayerSkeleton />}>
            <VideoActivity course={course} activity={activity} />
          </Suspense>
        );
      case 'TYPE_DOCUMENT':
        return (
          <Suspense fallback={<LoadingFallback />}>
            <DocumentPdfActivity course={course} activity={activity} />
          </Suspense>
        );
      case 'TYPE_ASSIGNMENT':
        return assignment ? (
          <Suspense fallback={<LoadingFallback />}>
            {/* AssignmentSubmissionProvider wraps AssignmentProvider (instead
                of being nested inside it) so that BOTH providers mount in the
                same render cycle and kick off their SWR calls in parallel.
                Otherwise AssignmentSubmissionProvider would wait for
                AssignmentProvider's gated load before firing its own
                requests, adding an extra round-trip phase. */}
            <AssignmentSubmissionProvider assignment_uuid={assignment?.assignment_uuid}>
              <AssignmentProvider assignment_uuid={assignment?.assignment_uuid} lang={contentLang.lang || undefined}>
                <AssignmentsTaskProvider>
                  <AssignmentStudentActivity />
                </AssignmentsTaskProvider>
              </AssignmentProvider>
            </AssignmentSubmissionProvider>
          </Suspense>
        ) : null;
      case 'TYPE_SCORM':
      case 'TYPE_LIVE_SESSION':
      case 'TYPE_PLAY':
        return (
          <Suspense fallback={<LoadingFallback />}>
            <UnavailableActivity />
          </Suspense>
        );
      default:
        return null;
    }
  }, [activity, course, assignment, orgslug, contentLang.lang]);

  // Past the last activity lies the course-end screen holding the certificate.
  const isLastActivity = currentIndex >= 0 && !nextActivity;

  // Navigate to an activity. A null target means "there is nothing after this
  // one"; on the final activity that means the course-end/certificate screen
  // rather than a dead end.
  const navigateToActivity = (activity: any) => {
    const cleanCourseUuid = course.course_uuid?.replace('course_', '');
    if (!activity) {
      if (isLastActivity) {
        router.push(getUriWithOrg(orgslug, '') + `/course/${cleanCourseUuid}/activity/end`);
      }
      return;
    }

    router.push(getUriWithOrg(orgslug, '') + `/course/${cleanCourseUuid}/activity/${activity.cleanUuid}`);
  };

  // Keyboard: j / k (or the arrow pointing forward / back in the reading
  // direction) step through lessons, ] / [ jump a whole chapter, f toggles
  // full screen, Space drives a video, c goes back to the course. Registered only once the course is known, and never on the
  // course-end screen, where there is no lesson to step from.
  const shortcutsReady = !!course && activityid !== 'end'
  const forwardArrow = isRTL ? 'arrowleft' : 'arrowright'
  const backArrow = isRTL ? 'arrowright' : 'arrowleft'
  useShortcut(
    { id: 'activity.next', keys: 'j', aliases: [forwardArrow], label: t('shortcuts.next_lesson'), group: 'page',
      run: () => navigateToActivity(nextActivity) },
    shortcutsReady && (!!nextActivity || isLastActivity),
  )
  useShortcut(
    { id: 'activity.prev', keys: 'k', aliases: [backArrow], label: t('shortcuts.previous_lesson'), group: 'page',
      run: () => navigateToActivity(prevActivity) },
    shortcutsReady && !!prevActivity,
  )

  // First lesson of the neighbouring chapters, skipping empty chapters.
  const chapterNeighbours = useMemo(() => {
    const chapters: any[] = course?.chapters ?? []
    const cleanId = activityid.replace('activity_', '')
    const here = chapters.findIndex((ch) =>
      (ch.activities ?? []).some((a: any) => a.activity_uuid?.replace('activity_', '') === cleanId))
    const firstOf = (ch: any) => {
      const a = (ch?.activities ?? [])[0]
      return a ? { ...a, cleanUuid: a.activity_uuid?.replace('activity_', '') } : null
    }
    const pick = (from: number, step: 1 | -1) => {
      for (let i = from; i >= 0 && i < chapters.length; i += step) {
        const a = firstOf(chapters[i])
        if (a) return a
      }
      return null
    }
    return here < 0
      ? { next: null, prev: null }
      : { next: pick(here + 1, 1), prev: pick(here - 1, -1) }
  }, [course, activityid])
  useShortcut(
    { id: 'activity.nextChapter', keys: ']', label: t('shortcuts.next_chapter'), group: 'page',
      run: () => navigateToActivity(chapterNeighbours.next) },
    shortcutsReady && !!chapterNeighbours.next,
  )
  useShortcut(
    { id: 'activity.prevChapter', keys: '[', label: t('shortcuts.previous_chapter'), group: 'page',
      run: () => navigateToActivity(chapterNeighbours.prev) },
    shortcutsReady && !!chapterNeighbours.prev,
  )

  useShortcut(
    { id: 'activity.fullscreen', keys: 'f', label: t('activities.reader.full_screen', 'Full screen'), group: 'page',
      run: fullscreen.toggle },
    shortcutsReady && fullscreen.supported,
  )
  useShortcut(
    { id: 'activity.playPause', keys: 'space', label: t('shortcuts.play_pause'), group: 'page',
      run: () => {
        const video = document.querySelector<HTMLVideoElement>('.video-js video, video')
        if (!video) return
        if (video.paused) void video.play()
        else video.pause()
      } },
    shortcutsReady && activity?.activity_type === 'TYPE_VIDEO',
  )
  useShortcut(
    { id: 'activity.course', keys: 'c', label: t('shortcuts.back_to_course'), group: 'page',
      run: () => router.push(getUriWithOrg(orgslug, coursePath({ slug: course?.slug, course_uuid: courseuuid }))) },
    !!course,
  )

  // Page-wide reader styles (theater.css): the chat dock and live banner
  // step aside while a lesson is open.
  useEffect(() => {
    if (!isLesson) return
    document.documentElement.classList.add('lh-reader-open')
    return () => document.documentElement.classList.remove('lh-reader-open')
  }, [isLesson])

  const upcomingType: string | undefined = allActivities[currentIndex]?.activity_type
  const darkStage = isLesson && (activity?.activity_type ?? upcomingType) === 'TYPE_VIDEO'
  const chromeIdle = useChromeIdle(darkStage)
  const swipeHandlers = useLessonSwipe({
    enabled: isLesson && isPhone,
    isRTL,
    onNext: () => navigateToActivity(nextActivity),
    onPrev: () => { if (prevActivity) navigateToActivity(prevActivity) },
  })

  // The course outline names this lesson's type before the activity itself
  // arrives: fetch the code that renders it meanwhile, so the content shows
  // as soon as its data does (a lesson used to wait for the editor's chunk
  // only after that, behind a spinner).
  const upcomingSubType: string | undefined = allActivities[currentIndex]?.activity_sub_type
  useEffect(() => {
    preloadActivityChunk(upcomingType, upcomingSubType)
  }, [upcomingType, upcomingSubType])

  // A video lesson: also open the connection its media will stream from.
  useEffect(() => {
    if (upcomingType !== 'TYPE_VIDEO') return
    try {
      const origin = new URL(getActivityHlsThumbnailsUrl('o', 'c', 'a', 's') ?? '', window.location.href).origin
      if (origin !== window.location.origin) preconnect(origin, { crossOrigin: 'use-credentials' })
    } catch {
      /* malformed config: nothing to warm */
    }
  }, [upcomingType])

  // The next lesson is a video: warm its code and its storyboard (the poster
  // frame), never the video itself.
  const orgUuid: string | undefined = org?.org_uuid
  const courseUuidFull: string | undefined = course?.course_uuid
  const nextVideoSprite: string | null = useMemo(() => {
    const hls = nextActivity?.activity_type === 'TYPE_VIDEO' ? nextActivity?.extra_metadata?.hls : null
    if (!hls || hls.status !== 'ready' || !hls.thumbnails?.url || !orgUuid || !courseUuidFull) return null
    return getActivityHlsThumbnailsUrl(orgUuid, courseUuidFull, nextActivity.activity_uuid, hls.thumbnails.url)
  }, [nextActivity, orgUuid, courseUuidFull])
  const nextIsVideo = nextActivity?.activity_type === 'TYPE_VIDEO'
  useEffect(() => {
    if (!nextIsVideo) return
    const idle = (window as any).requestIdleCallback ?? ((cb: () => void) => setTimeout(cb, 1500))
    const cancel = (window as any).cancelIdleCallback ?? clearTimeout
    const handle = idle(() => {
      void loadVideoActivity()
      if (nextVideoSprite) {
        const img = new Image()
        img.fetchPriority = 'low'
        img.src = nextVideoSprite
      }
    })
    return () => cancel(handle)
  }, [nextIsVideo, nextVideoSprite])


  async function getAssignmentUI() {
    const assignment = await getAssignmentFromActivityUUID(activity.activity_uuid, access_token)
    setAssignment(assignment.data)
  }

  useEffect(() => {
    if (activity?.activity_type == 'TYPE_ASSIGNMENT') getAssignmentUI();
  }
    , [activity, pathname])

  // Without this a failed course fetch (e.g. a signed-out visitor on a
  // members-only course) left the skeleton below spinning forever.
  if (!course && courseError) {
    return <CourseAccessError error={courseError} orgslug={orgslug} />
  }

  if (courseLoading || !course) {
    return <ActivityPageSkeleton />
  }

  const activityNameFromCourse = allActivities[currentIndex]?.name ?? ''
  const displayName = activity?.name ?? activityNameFromCourse
  const displayActivityType = allActivities[currentIndex]?.activity_type

  if (activity?.is_locked && activity?.drip_reason) {
    return (
      <DripGate
        activityName={displayName}
        dripReason={activity.drip_reason}
        dripUnlockAt={activity.drip_unlock_at}
        requiredWorkName={activity.required_work_name}
        requiredWorkHref={
          activity.required_work_uuid
            ? getUriWithOrg(orgslug, '') + `/course/${String(courseuuid).replace(/^course_/, '')}/activity/${String(activity.required_work_uuid).replace(/^activity_/, '')}`
            : null
        }
        courseHref={getUriWithOrg(orgslug, coursePath({ slug: course?.slug, course_uuid: courseuuid }))}
      />
    )
  }

  if (activity?.is_locked) {
    const isAuthenticated = session?.status === 'authenticated'
    return (
      <GeneralWrapperStyled>
        <div className="max-w-2xl mx-auto my-16 bg-white rounded-2xl border border-gray-200/80 shadow-sm p-8 text-center">
          <div className="mx-auto w-14 h-14 rounded-full bg-rose-50 flex items-center justify-center mb-4">
            <Lock className="text-rose-500" size={24} />
          </div>
          <h1 className="text-xl font-semibold text-gray-900 mb-2">
            {t('course.locked_title', 'This activity is locked')}
          </h1>
          <p className="text-sm text-gray-500 mb-6 leading-relaxed">
            {isAuthenticated
              ? t('course.locked_restricted', 'You need to be a member of the right user group to access this. Ask a course admin to add you.')
              : t('course.locked_auth_required', 'You need to sign in to access this activity.')}
          </p>
          <div className="flex flex-col sm:flex-row gap-2 justify-center">
            {!isAuthenticated && (
              <Link
                href={getUriWithOrg(orgslug, '/login')}
                className="lh-t-btn inline-flex items-center justify-center px-4 py-2 bg-gray-900 text-white rounded-lg text-sm font-semibold hover:bg-gray-800 transition-colors"
              >
                {t('auth.sign_in', 'Sign in')}
              </Link>
            )}
            <Link
              href={getUriWithOrg(orgslug, coursePath({ slug: course?.slug, course_uuid: courseuuid }))}
              className="inline-flex items-center justify-center px-4 py-2 bg-gray-100 text-gray-700 rounded-lg text-sm font-semibold hover:bg-gray-200 transition-colors"
            >
              {t('course.back_to_course', 'Back to course')}
            </Link>
          </div>
        </div>
      </GeneralWrapperStyled>
    )
  }

  const canShowActivity = !!activity && activity.published == true && activity.content.paid_access != false
  const isVideo = activity?.activity_type === 'TYPE_VIDEO'
  const cleanActivityId = (activity?.activity_uuid ?? activityid).replace('activity_', '')

  const lessonTools = (
    <>
      <ContentLanguageSwitcher course={course} onChange={contentLang.setLanguage} size="sm" className="shrink-0" />
      {canShowActivity && (
        <AuthenticatedClientElement checkMethod="authentication">
          {isPhone ? (
            <NotesButton activityUuid={activity.activity_uuid} variant="icon" dark={darkStage} />
          ) : (
            <div className="flex items-center gap-2">
              <div className={darkStage ? 'lh-reader-dark-dropdown' : ''}>
                <ActivityChapterDropdown course={course} currentActivityId={cleanActivityId} orgslug={orgslug} trailData={trailData} />
              </div>
              {activity.activity_type != 'TYPE_ASSIGNMENT' && (
                <Suspense fallback={null}>
                  <AIActivityAsk activity={activity} />
                </Suspense>
              )}
              <NotesButton activityUuid={activity.activity_uuid} dark={darkStage} />
            </div>
          )}
        </AuthenticatedClientElement>
      )}
    </>
  )

  return (
    <>
      <CourseProvider courseuuid={course?.course_uuid} initialCourseStructure={course} lang={contentLang.lang || undefined}>
        {/* Common ancestor of BOTH the task editors and the Submit button, which
            live in disjoint AssignmentSubmissionProvider subtrees. Lets Submit
            flush unsaved task answers before grading (avoids silent 0%). */}
        <AssignmentDirtyTasksProvider>
        <AIChatBotProvider>
          {/* The AI panel wrapper's code is preloaded with the page; if it is
              still on its way, the lesson skeleton stays (never a blank page). */}
          <Suspense fallback={<ActivityPageSkeleton />}>
            <AISidePanelContentWrapper>
              {!isLesson ? (
                <div className="max-w-(--breakpoint-2xl) mx-auto px-4 sm:px-6 lg:px-8 py-5 tracking-tight relative">
                  <CourseEndView
                    courseName={course.name}
                    orgslug={orgslug}
                    courseUuid={course.course_uuid}
                    thumbnailImage={course.thumbnail_image}
                    course={course}
                    trailData={trailData}
                  />
                </div>
              ) : (
                <div
                  data-reader={darkStage ? 'dark' : 'light'}
                  className={`lh-reader relative min-h-dvh ${darkStage ? 'bg-[#0b0b0c] text-white [color-scheme:dark]' : 'bg-white'}`}
                  {...swipeHandlers}
                >
                  <ReaderTopBar
                    course={course}
                    orgslug={orgslug}
                    courseuuid={courseuuid}
                    activityName={displayName}
                    activityId={activityid}
                    trailData={trailData}
                    dark={darkStage}
                    idle={chromeIdle}
                    actions={lessonTools}
                  />
                  <div className="lh-reader-body relative mx-auto w-full max-w-(--breakpoint-2xl) px-4 pt-6 sm:px-8 sm:pt-10">
                    {!darkStage && (
                      <LessonHeading
                        name={displayName}
                        chapterName={allActivities[currentIndex]?.chapterName}
                        lang={activity?.locale || courseContentLang}
                        requirement={requirementOf(requiredWork, activity?.activity_uuid)}
                      />
                    )}
                    {activityLoading || !activity ? (
                      <ActivityContentSkeleton activityType={displayActivityType} />
                    ) : activity.published == false ? (
                      <p className="mx-auto max-w-[44rem] rounded-xl bg-neutral-100 p-6 font-semibold text-neutral-700">
                        {t('activities.not_published_yet')}
                      </p>
                    ) : activity.published == true ? (
                      <>
                        {fallbackNotice && <TranslationFallbackNotice locale={servedLocale(course)} className="mb-3" />}
                        <div className="lh-reader-stage relative flex gap-6">
                          <div className={`relative isolate mx-auto w-full min-w-0 flex-1 ${stageClass(activity.activity_type)}`} style={{ zIndex: 'var(--z-base)' }}>
                            {/* lang/dir of the language the content is in (dir only for RTL). */}
                            <div className="contents" {...activityContentAttrs}>
                              <PracticePopupProvider
                                steps={currentIndex >= 0 ? {
                                  position: currentIndex + 1,
                                  total: allActivities.length,
                                  back: prevActivity ? () => navigateToActivity(prevActivity) : undefined,
                                  next: nextActivity || isLastActivity ? () => navigateToActivity(nextActivity) : undefined,
                                } : undefined}
                              >
                                {activityContent}
                              </PracticePopupProvider>
                            </div>
                          </div>
                          <Suspense fallback={null}>
                            <AISidePanelInline activity={activity} />
                          </Suspense>
                          <AuthenticatedClientElement checkMethod="authentication">
                            <NotesHost activity={activity} shortcutsReady={shortcutsReady} />
                          </AuthenticatedClientElement>
                        </div>
                      </>
                    ) : null}

                    {canShowActivity && (
                      <div className="mx-auto mt-12 flex max-w-[44rem] flex-wrap items-center justify-center gap-2">
                        <ActivityShareDropdown
                          activityName={activity.name}
                          activityUrl={typeof window !== 'undefined' ? window.location.href : ''}
                          orgslug={orgslug}
                          courseUuid={course.course_uuid}
                          activityId={cleanActivityId}
                          activityType={activity.activity_type}
                        />
                        {contributorStatus === 'ACTIVE' && activity.activity_type == 'TYPE_DYNAMIC' && (
                          <Link
                            href={getUriWithOrg(orgslug, '') + `/course/${courseuuid}/activity/${activityid}/edit`}
                            className={buttonClass('secondary', 'md')}
                          >
                            <PencilSimple size={14} />
                            {t('courses.contribute')}
                          </Link>
                        )}
                      </div>
                    )}

                    {/* Previous · the lesson's own control · next. Phones get the
                        bottom bar instead; only one is mounted so the actions
                        (and an assignment's submit / grade dialogs) exist once. */}
                    {!isPhone && canShowActivity && (
                      <div
                        className={`lh-reader-dock pointer-events-none fixed inset-x-0 bottom-0 flex justify-center px-4 transition-opacity duration-500 motion-reduce:transition-none ${chromeIdle ? 'opacity-0' : 'opacity-100'}`}
                        style={{ zIndex: 'var(--z-nav)', paddingBottom: 'max(16px, var(--lh-safe-bottom))' }}
                      >
                        <ActivityNavBar dark={isVideo} className="pointer-events-auto">
                          <PreviousActivityButton course={course} currentActivityId={activity.id} orgslug={orgslug} dark={isVideo} />
                          <ActivityActions
                            activity={activity}
                            activityid={activityid}
                            course={course}
                            orgslug={orgslug}
                            assignment={assignment}
                            trailData={trailData}
                            dark={isVideo}
                          />
                          {allActivities.length >= 4 && currentIndex >= 0 && (
                            <NavProgressHint current={currentIndex + 1} total={allActivities.length} dark={isVideo} />
                          )}
                          <NavDivider dark={isVideo} />
                          <NextActivityButton course={course} currentActivityId={activity.id} orgslug={orgslug} dark={isVideo} />
                        </ActivityNavBar>
                      </div>
                    )}

                    {isPhone && canShowActivity && (
                      <MobileActivityBar
                        course={course}
                        currentActivityId={activityid}
                        orgslug={orgslug}
                        trailData={trailData}
                        dark={isVideo}
                      >
                        <ActivityActions
                          activity={activity}
                          activityid={activityid}
                          course={course}
                          orgslug={orgslug}
                          assignment={assignment}
                          trailData={trailData}
                          dark={isVideo}
                          compact
                        />
                      </MobileActivityBar>
                    )}

                    <div className="h-24 md:h-28" />
                  </div>
                </div>
              )}
            </AISidePanelContentWrapper>
          </Suspense>
        </AIChatBotProvider>
        </AssignmentDirtyTasksProvider>
      </CourseProvider>
    </>
  )
}

export function MarkStatus(props: {
  activity: any
  activityid: string
  course: any
  orgslug: string,
  trailData: any
  dark?: boolean
  /** Single-line pill for the phone activity bar; no first-run tooltips. */
  compact?: boolean
}) {
  const { t } = useTranslation()
  const router = useRouter()
  const session = useLHSession() as any;
  const org = useOrg() as any;
  const { isUserPartOfTheOrg } = useOrgMembership();
  const queryClient = useQueryClient();
  const { track } = useLHAnalytics('learner');
  // Same language list the page reads with, so the warmed entry is the one
  // the next lesson actually uses (a lang-less prefetch was a second fetch).
  const nextContentLang = useContentLanguage();
  const nextLang = nextContentLang.lang || undefined;
  const _isMobile = useMediaQuery('(max-width: 768px)')
  const [isLoading, setIsLoading] = React.useState(false);

  const areAllActivitiesCompleted = () =>
    willCompleteCourse(props.trailData, props.course, props.activity.id);

  const findNextActivity = () => {
    const flat: any[] = [];
    let currentIndex = -1;
    props.course?.chapters?.forEach((chapter: any) => {
      chapter.activities?.forEach((activity: any) => {
        flat.push(activity);
        if (activity.id === props.activity?.id) {
          currentIndex = flat.length - 1;
        }
      });
    });
    return currentIndex >= 0 && currentIndex < flat.length - 1 ? flat[currentIndex + 1] : null;
  };

  // Completing an activity moves the learner to the next one, so warm its data
  // and route now; the navigation then renders from cache.
  const nextActivityUuid = findNextActivity()?.activity_uuid?.replace('activity_', '');
  const accessToken = session.data?.tokens?.access_token;
  useEffect(() => {
    if (!isUserPartOfTheOrg || !nextActivityUuid || !nextContentLang.ready) return;
    const cleanCourseUuid = props.course.course_uuid.replace('course_', '');
    prefetchRouteFull(router, getUriWithOrg(props.orgslug, '') + `/course/${cleanCourseUuid}/activity/${nextActivityUuid}`);
    queryClient.prefetchQuery(activityQueryOptions(nextActivityUuid, accessToken, nextLang));
  }, [isUserPartOfTheOrg, nextActivityUuid, accessToken, nextLang, nextContentLang.ready, props.course.course_uuid, props.orgslug, queryClient, router]);

  async function markActivityAsCompleteFront() {
    const trailKey = queryKeys.trail.org(org?.id);
    // A refetch already in flight would land after the optimistic write below
    // and briefly undo it.
    await queryClient.cancelQueries({ queryKey: trailKey });
    const previousTrail = queryClient.getQueryData(trailKey);
    try {
      const willCompleteAll = areAllActivitiesCompleted();
      const nextActivity = findNextActivity();
      const cleanCourseUuid = props.course.course_uuid.replace('course_', '');
      setIsLoading(true);

      // Show the activity as done right away; the server's trail replaces this
      // once the request settles.
      queryClient.setQueryData(trailKey, (trail: any) => trail && {
        ...trail,
        runs: trail.runs?.map((run: any) =>
          run.course?.course_uuid?.replace('course_', '') === cleanCourseUuid
            ? { ...run, steps: [...(run.steps || []), { activity_id: props.activity.id, course_id: run.course_id, complete: true }] }
            : run
        ),
      });

      const request = markActivityAsComplete(
        props.orgslug,
        props.course.course_uuid,
        props.activity.activity_uuid,
        session.data?.tokens?.access_token
      ).then((trail: any) => {
        // The response is the updated trail, so no refetch is needed.
        if (trail?.runs) queryClient.setQueryData(trailKey, trail);
      });

      // The end page shows the certificate, which the request creates, so only
      // that navigation waits for it. Moving on to the next activity does not.
      if (willCompleteAll || !nextActivity) {
        await request;
      } else {
        request.catch(() => {
          queryClient.setQueryData(trailKey, previousTrail);
          toast.error(t('activities.failed_mark_complete'));
        });
      }

      track(AnalyticsEvent.ActivityMarkedComplete, {
        activity_uuid: props.activity.activity_uuid,
        course_uuid: props.course.course_uuid,
        activity_type: props.activity.activity_type,
        will_complete_course: willCompleteAll,
        has_next_activity: !!nextActivity,
      });
      // North-star terminal event: the learner just finished the whole course.
      if (willCompleteAll) {
        track(AnalyticsEvent.CourseCompleted, {
          course_uuid: props.course.course_uuid,
        });
      }

      if (willCompleteAll || !nextActivity) {
        router.push(getUriWithOrg(props.orgslug, '') + `/course/${cleanCourseUuid}/activity/end`);
      } else {
        const nextUuid = nextActivity.activity_uuid?.replace('activity_', '');
        router.push(getUriWithOrg(props.orgslug, '') + `/course/${cleanCourseUuid}/activity/${nextUuid}`);
      }
    } catch (error) {
      console.error('Error marking activity as complete:', error);
      queryClient.setQueryData(trailKey, previousTrail);
      toast.error(t('activities.failed_mark_complete'));
    } finally {
      setIsLoading(false);
    }
  }

  async function unmarkActivityAsCompleteFront() {
    const trailKey = queryKeys.trail.org(org?.id);
    try {
      setIsLoading(true);

      const trail = await unmarkActivityAsComplete(
        props.orgslug,
        props.course.course_uuid,
        props.activity.activity_uuid,
        session.data?.tokens?.access_token
      );

      // The response is the updated trail, and course metadata carries no
      // progress, so neither needs a refetch.
      if (trail?.runs) {
        queryClient.setQueryData(trailKey, trail);
      } else {
        await queryClient.invalidateQueries({ queryKey: trailKey });
      }
      // No confirmation dialog: undoing is one click away in the toast. Undo
      // marks it done again in place (no jump to the next activity).
      toast(
        (tt) => (
          <span className="flex items-center gap-3 text-sm">
            {t('activities.nav.marked_not_done', 'Marked as not done')}
            <button
              type="button"
              className="font-semibold text-neutral-900 underline underline-offset-2"
              onClick={async () => {
                toast.dismiss(tt.id);
                try {
                  const next = await markActivityAsComplete(
                    props.orgslug,
                    props.course.course_uuid,
                    props.activity.activity_uuid,
                    session.data?.tokens?.access_token
                  );
                  if (next?.runs) queryClient.setQueryData(trailKey, next);
                  else await queryClient.invalidateQueries({ queryKey: trailKey });
                } catch {
                  toast.error(t('activities.failed_mark_complete'));
                }
              }}
            >
              {t('activities.nav.undo', 'Undo')}
            </button>
          </span>
        ),
        { duration: 5000 }
      );
    } catch (_error) {
      toast.error(t('activities.failed_unmark_complete'));
    } finally {
      setIsLoading(false);
    }
  }

  const isActivityCompleted = () => {
    // Clean up course UUID by removing 'course_' prefix if it exists
    const cleanCourseUuid = props.course.course_uuid?.replace('course_', '');
    
    let run = props.trailData?.runs?.find(
      (run: any) => {
        const cleanRunCourseUuid = run.course?.course_uuid?.replace('course_', '');
        return cleanRunCourseUuid === cleanCourseUuid;
      }
    );

    if (run) {
      // Find the step that matches the current activity
      return run.steps.find(
        (step: any) => step.activity_id === props.activity.id && step.complete === true
      );
    }
    return false;
  }

  const completed = !!props.trailData && !!isActivityCompleted()
  // `m` only ever marks; undoing is a deliberate click on the Completed pill.
  useShortcut(
    { id: 'activity.complete', keys: 'm', label: t('shortcuts.mark_complete'), group: 'page',
      run: () => { if (!isLoading) markActivityAsCompleteFront() } },
    !!props.trailData && isUserPartOfTheOrg && !completed,
  )

  // Don't render until we have trail data
  if (!props.trailData) {
    return null;
  }

  // Don't show progress tracking for non-members
  if (!isUserPartOfTheOrg) {
    return null;
  }

  // One clear control: an outline "Mark as complete" (M), then a soft success
  // pill once done; clicking the pill undoes it (with an Undo toast).
  const opts = { dark: props.dark, compact: props.compact }
  return completed ? (
    <button
      type="button"
      role="checkbox"
      aria-checked="true"
      // A role=checkbox button gets no name from its contents in Chromium or
      // WebKit; without this screen readers announce an unlabeled checkbox.
      aria-label={t('activities.mark_as_complete')}
      onClick={!isLoading ? unmarkActivityAsCompleteFront : undefined}
      disabled={isLoading}
      title={t('activities.nav.undo_hint', 'Completed. Click to mark as not done')}
      className={navControlClass('done', opts)}
    >
      {isLoading ? <CircleNotch size={17} className="animate-spin" /> : <PhCheckCircle size={17} weight="fill" className="lh-t-accent shrink-0" />}
      {t('common.completed')}
    </button>
  ) : (
    <button
      type="button"
      role="checkbox"
      aria-checked="false"
      aria-label={t('activities.mark_as_complete')}
      aria-keyshortcuts="m"
      onClick={!isLoading ? markActivityAsCompleteFront : undefined}
      disabled={isLoading}
      className={navControlClass('todo', opts)}
    >
      {isLoading ? (
        <CircleNotch size={17} className="animate-spin shrink-0" />
      ) : (
        <PhCheckCircle size={17} className={`shrink-0 transition-colors ${props.dark ? 'text-white/50 group-hover:text-white' : 'text-neutral-400 group-hover:text-neutral-700'}`} />
      )}
      {isLoading ? t('activities.marking') : t('activities.mark_as_complete')}
      {!props.compact && <Keys keys="m" tone={props.dark ? 'onDark' : 'muted'} className="ms-0.5" />}
    </button>
  )
}

function NextActivityButton({ course, currentActivityId, orgslug, dark = false }: { course: any, currentActivityId: string, orgslug: string, dark?: boolean }) {
  const router = useRouter();

  const findNextActivity = () => {
    let allActivities: any[] = [];
    let currentIndex = -1;

    // Flatten all activities from all chapters
    course.chapters.forEach((chapter: any) => {
      chapter.activities.forEach((activity: any) => {
        const cleanActivityUuid = activity.activity_uuid?.replace('activity_', '');
        allActivities.push({
          ...activity,
          cleanUuid: cleanActivityUuid,
          chapterName: chapter.name
        });

        // Check if this is the current activity
        if (activity.id === currentActivityId) {
          currentIndex = allActivities.length - 1;
        }
      });
    });

    // Get next activity
    return currentIndex < allActivities.length - 1 ? allActivities[currentIndex + 1] : null;
  };

  const nextActivity = findNextActivity();

  // On the LAST activity, Next advances to the course-end screen (which holds
  // the certificate) instead of disappearing. Previously the only route there
  // was the trophy icon on the progress bar, which learners did not find, and
  // it was unreachable altogether for anyone who had already marked the final
  // activity complete on an earlier visit.
  const isLastActivity = !nextActivity;
  const cleanCourseUuid = course.course_uuid?.replace('course_', '');

  const navigateToActivity = () => {
    router.push(
      isLastActivity
        ? getUriWithOrg(orgslug, '') + `/course/${cleanCourseUuid}/activity/end`
        : getUriWithOrg(orgslug, '') + `/course/${cleanCourseUuid}/activity/${nextActivity.cleanUuid}`
    );
  };

  return (
    <NavStepButton
      direction="next"
      title={isLastActivity ? '' : nextActivity.name}
      finish={isLastActivity}
      onClick={navigateToActivity}
      dark={dark}
    />
  );
}

function PreviousActivityButton({ course, currentActivityId, orgslug, dark = false }: { course: any, currentActivityId: string, orgslug: string, dark?: boolean }) {
  const router = useRouter();

  const findPreviousActivity = () => {
    let allActivities: any[] = [];
    let currentIndex = -1;

    // Flatten all activities from all chapters
    course.chapters.forEach((chapter: any) => {
      chapter.activities.forEach((activity: any) => {
        const cleanActivityUuid = activity.activity_uuid?.replace('activity_', '');
        allActivities.push({
          ...activity,
          cleanUuid: cleanActivityUuid,
          chapterName: chapter.name
        });

        // Check if this is the current activity
        if (activity.id === currentActivityId) {
          currentIndex = allActivities.length - 1;
        }
      });
    });

    // Get previous activity
    return currentIndex > 0 ? allActivities[currentIndex - 1] : null;
  };

  const previousActivity = findPreviousActivity();

  if (!previousActivity) return null;

  const navigateToActivity = () => {
    const cleanCourseUuid = course.course_uuid?.replace('course_', '');
    router.push(getUriWithOrg(orgslug, '') + `/course/${cleanCourseUuid}/activity/${previousActivity.cleanUuid}`);
  };

  return (
    <>
      <NavStepButton direction="prev" title={previousActivity.name} onClick={navigateToActivity} dark={dark} />
      <NavDivider dark={dark} />
    </>
  );
}

export default ActivityClient

/** Read-only status for a play activity: passing the play completes it. */