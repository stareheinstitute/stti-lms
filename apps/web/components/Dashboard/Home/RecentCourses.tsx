'use client'
import React, { useMemo } from 'react'
import Link from 'next/link'
import { useTranslation } from 'react-i18next'
import { useOrg } from '@components/Contexts/OrgContext'
import { getCourseThumbnailMediaDirectory } from '@services/media/media'
import ThumbnailImage from '@components/Objects/Thumbnails/ThumbnailImage'
import { Panel, formatRelative } from '@/design'
import { useHomeCourses } from './homeData'
import { CardLink, ListSkeleton } from './homeKit'

const RECENT_COURSES = 4

const edited = (course: any) => new Date(course.update_date || course.creation_date || 0).getTime() || 0

/** The courses last worked on, one tap from their content. */
export default function RecentCourses() {
  const { t } = useTranslation()
  const { data, isLoading } = useHomeCourses()
  // Most recently edited first, whatever order the API returns.
  const courses = useMemo(() => [...(data ?? [])].sort((a, b) => edited(b) - edited(a)).slice(0, RECENT_COURSES), [data])
  // With no course yet, the first-course panel above speaks for this block.
  if (!isLoading && courses.length === 0) return null

  return (
    <Panel as="section" className="overflow-hidden">
      <div className="flex items-center justify-between gap-3 px-5 pb-1 pt-4">
        <h2 className="text-sm font-semibold text-neutral-900">{t('dashboard.home.recent_courses')}</h2>
        <CardLink href="/dash/courses">{t('dashboard.home.view_all')}</CardLink>
      </div>
      {isLoading ? (
        <ListSkeleton rows={RECENT_COURSES} />
      ) : (
        <ul className="pb-2">
          {courses.map((course: any) => (
            <CourseRow key={course.course_uuid} course={course} />
          ))}
        </ul>
      )}
    </Panel>
  )
}

function CourseRow({ course }: { course: any }) {
  const { t, i18n } = useTranslation()
  const org = useOrg() as any
  const id = course.course_uuid?.replace('course_', '')
  const thumbnail = course.thumbnail_image
    ? getCourseThumbnailMediaDirectory(org?.org_uuid, course.course_uuid, course.thumbnail_image)
    : null
  const state = course.published ? t('courses.published') : t('dashboard.courses.home.draft')
  return (
    <li>
      <Link
        prefetch={false}
        href={`/dash/courses/course/${id}/content`}
        className="flex items-center gap-3 px-5 py-2 transition-colors hover:bg-neutral-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-neutral-900/20"
      >
        <ThumbnailImage src={thumbnail} alt="" className="aspect-video w-14 shrink-0 rounded-md ring-1 ring-black/5" />
        <span className="min-w-0 flex-1">
          <span dir="auto" className="block truncate text-sm font-medium text-neutral-900">{course.name}</span>
          <span className="block truncate text-xs text-neutral-500">
            {[state, formatRelative(course.update_date, i18n.language)].filter(Boolean).join(' · ')}
          </span>
        </span>
      </Link>
    </li>
  )
}
