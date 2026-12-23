'use client'
import React from 'react'
import Link from 'next/link'
import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { ArrowRight, Play } from '@/lib/icons'
import ThumbnailImage from '@components/Objects/Thumbnails/ThumbnailImage'
import { courseCardThumbnail } from '@components/Objects/Thumbnails/CourseCard'
import ProgressBar from '@components/Objects/Courses/ProgressBar'
import { useCourseProgress } from '@components/Pages/Courses/courseProgress'
import { buttonClass } from '@components/Dashboard/Shared/DashKit/DashKit'
import { useLHSession } from '@components/Contexts/LHSessionContext'
import { useContentLanguage } from '@/hooks/useContentLanguage'
import { queryKeys } from '@/lib/query/keys'
import { coursePath } from '@/lib/seo/paths'
import { getCourseMetadata } from '@services/courses/courses'
import { getUriWithOrg } from '@services/config/config'
import type { ResumableRun } from '@/lib/courses/resumableRuns'

// Beside the featured course; the rest are on the learner's own courses page.
const OTHERS_SHOWN = 3

type Props = {
  /** Started, unfinished courses, most recent first. */
  runs: ResumableRun[]
  trail: any
  orgslug: string
  orgUuid?: string
  /** The catalogue list, whose names are already in the learner's language. */
  catalog: any[]
}

/**
 * The top of the catalogue for someone mid-course: the last course they
 * studied with its next lesson one click away, and their other open courses
 * beside it. Renders nothing when there is nothing to resume.
 */
export default function ResumeLearning({ runs, trail, orgslug, orgUuid, catalog }: Props) {
  const { t } = useTranslation()
  if (runs.length === 0) return null
  const localized = (run: ResumableRun) => ({
    ...run,
    course: catalog.find((c) => c.course_uuid === run.courseUuid) ?? run.course,
  })
  const [featured, ...others] = runs.map(localized)

  return (
    <section aria-labelledby="resume-heading">
      <div className="flex items-baseline justify-between gap-3">
        <h2 id="resume-heading" className="text-lg font-semibold text-neutral-900">
          {t('learner.catalog.continue_learning', 'Continue learning')}
        </h2>
        <Link
          href={getUriWithOrg(orgslug, '/trail')}
          className="lh-t-link inline-flex items-center gap-1 text-sm font-medium text-neutral-500 hover:text-neutral-900"
        >
          {t('courses.my_courses')}
          <ArrowRight size={14} className="rtl:rotate-180" />
        </Link>
      </div>

      <div className={`mt-3 grid gap-4 ${others.length ? 'lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]' : ''}`}>
        <FeaturedCourse run={featured} trail={trail} orgslug={orgslug} orgUuid={orgUuid} />
        {others.length > 0 && (
          <ul className="flex flex-col divide-y divide-neutral-100 rounded-2xl bg-white nice-shadow p-2">
            {others.slice(0, OTHERS_SHOWN).map((run) => (
              <OtherCourse key={run.courseUuid} run={run} orgslug={orgslug} orgUuid={orgUuid} />
            ))}
          </ul>
        )}
      </div>
    </section>
  )
}

function FeaturedCourse({ run, trail, orgslug, orgUuid }: { run: ResumableRun } & Pick<Props, 'trail' | 'orgslug' | 'orgUuid'>) {
  const { t } = useTranslation()
  const session = useLHSession() as any
  const token = session?.data?.tokens?.access_token
  const { lang, ready } = useContentLanguage()
  const uuid = run.courseUuid.replace('course_', '')
  // The same entry the course page reads, so opening it afterwards is instant.
  const { data: course } = useQuery({
    queryKey: queryKeys.courses.meta(uuid, lang || undefined),
    queryFn: () => getCourseMetadata(uuid, {}, token, { slim: true, lang: lang || undefined }),
    enabled: !!token && ready,
    staleTime: 60_000,
  })
  const progress = useCourseProgress({ course, trailData: trail, orgslug })
  const next = progress.flat.find((item) => !item.done && !item.locked)
  const courseHref = getUriWithOrg(orgslug, coursePath(run.course))

  return (
    <article className="lh-t-card flex flex-col overflow-hidden rounded-2xl bg-white nice-shadow sm:flex-row">
      <Link
        href={courseHref}
        tabIndex={-1}
        aria-hidden="true"
        className="relative block aspect-video shrink-0 bg-neutral-100 sm:aspect-auto sm:w-[46%]"
      >
        <ThumbnailImage
          src={courseCardThumbnail(orgUuid, run.course)}
          loading="eager"
          fetchPriority="high"
          className="absolute inset-0 h-full w-full"
        />
      </Link>
      <div className="flex min-w-0 flex-1 flex-col justify-center p-5 sm:p-7">
        <Link
          href={courseHref}
          dir="auto"
          className="lh-t-heading text-xl font-semibold leading-snug text-neutral-900 text-balance line-clamp-2 hover:underline underline-offset-4 sm:text-2xl"
        >
          {run.course.name}
        </Link>
        {/* Holds its line while the lesson name loads, so the button stays put. */}
        <p className="mt-2 min-h-5 text-sm text-neutral-600 line-clamp-1" dir="auto">
          {next && t('learner.catalog.next_lesson', { defaultValue: 'Next: {{name}}', name: next.activity.name })}
        </p>
        <ProgressBar done={run.done} total={run.total} className="mt-5" />
        <Link href={next?.href ?? courseHref} className={buttonClass('primary', 'lg', 'mt-5 w-full sm:w-auto sm:self-start sm:px-7')}>
          <Play size={14} weight="fill" />
          {t('learner.catalog.continue', 'Continue')}
        </Link>
      </div>
    </article>
  )
}

function OtherCourse({ run, orgslug, orgUuid }: { run: ResumableRun } & Pick<Props, 'orgslug' | 'orgUuid'>) {
  return (
    <li className="flex flex-1">
      <Link
        href={getUriWithOrg(orgslug, coursePath(run.course))}
        className="flex w-full items-center gap-3 rounded-xl p-3 transition-colors hover:bg-neutral-50"
      >
        <ThumbnailImage
          src={courseCardThumbnail(orgUuid, run.course)}
          loading="lazy"
          className="aspect-video w-20 shrink-0 rounded-lg"
        />
        <span className="min-w-0 flex-1">
          <span className="block text-sm font-semibold leading-snug text-neutral-900 line-clamp-1" dir="auto">
            {run.course.name}
          </span>
          <ProgressBar done={run.done} total={run.total} className="mt-2" />
        </span>
      </Link>
    </li>
  )
}
