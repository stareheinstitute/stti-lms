'use client'
import React, { useEffect, useRef, useState } from 'react'
import Link from 'next/link'
import { useTranslation } from 'react-i18next'
import { ArrowsIn, ArrowsOut, ChevronLeft } from '@/lib/icons'
import { getUriWithOrg } from '@services/config/config'
import { ShortcutHint } from '@components/Objects/Shortcuts/ShortcutHint'
import { useCourseProgress } from '@components/Pages/Courses/courseProgress'
import { useFullscreen } from '@components/Pages/Activity/useFullscreen'
import { coursePath } from '@/lib/seo/paths'

/**
 * True while a video plays and the pointer has been still for a moment: the
 * reader chrome fades out so the picture has the screen. Any pointer, key or
 * touch brings it back. Off whenever `enabled` is false.
 */
export function useChromeIdle(enabled: boolean, delay = 2600): boolean {
  const [idle, setIdle] = useState(false)
  useEffect(() => {
    if (!enabled) return
    let timer: ReturnType<typeof setTimeout> | undefined
    let playing = false
    const arm = () => {
      setIdle(false)
      if (timer) clearTimeout(timer)
      if (playing) timer = setTimeout(() => setIdle(true), delay)
    }
    // Media events don't bubble; capture them on the document.
    const onPlay = (e: Event) => {
      if (!(e.target instanceof HTMLVideoElement)) return
      playing = true
      arm()
    }
    const onStop = (e: Event) => {
      if (!(e.target instanceof HTMLVideoElement)) return
      playing = false
      arm()
    }
    const video = document.querySelector<HTMLVideoElement>('.sttihub-player video')
    playing = !!video && !video.paused
    arm()
    document.addEventListener('play', onPlay, true)
    document.addEventListener('pause', onStop, true)
    document.addEventListener('ended', onStop, true)
    const opts = { passive: true } as const
    window.addEventListener('pointermove', arm, opts)
    window.addEventListener('pointerdown', arm, opts)
    window.addEventListener('keydown', arm)
    return () => {
      if (timer) clearTimeout(timer)
      document.removeEventListener('play', onPlay, true)
      document.removeEventListener('pause', onStop, true)
      document.removeEventListener('ended', onStop, true)
      window.removeEventListener('pointermove', arm)
      window.removeEventListener('pointerdown', arm)
      window.removeEventListener('keydown', arm)
      setIdle(false)
    }
  }, [enabled, delay])
  return enabled && idle
}

const SWIPE_MIN_PX = 72
const SWIPE_MAX_MS = 700

/** Whether a touch that starts at `el` belongs to something that scrolls or drags sideways. */
function ownsHorizontalGesture(el: Element | null, stop: Element | null): boolean {
  for (let node = el; node && node !== stop; node = node.parentElement) {
    if (node.matches('dialog, input, textarea, select, [role="slider"], .media-slider, .media-time-slider, .media-volume-slider')) return true
    const style = getComputedStyle(node)
    if ((style.overflowX === 'auto' || style.overflowX === 'scroll') && node.scrollWidth > node.clientWidth + 1) return true
  }
  return false
}

/**
 * Horizontal swipe to step between lessons on a touchscreen. Ignores vertical
 * scrolls, slow drags and anything starting in a pop-up, a slider, a field or a
 * strip that scrolls sideways itself. `forward` follows the reading direction.
 */
export function useLessonSwipe({ enabled, isRTL, onNext, onPrev }: { enabled: boolean; isRTL: boolean; onNext: () => void; onPrev: () => void }) {
  const start = useRef<{ x: number; y: number; t: number; skip: boolean } | null>(null)
  const onTouchStart = (e: React.TouchEvent<HTMLElement>) => {
    if (!enabled || e.touches.length !== 1) {
      start.current = null
      return
    }
    const touch = e.touches[0]
    start.current = {
      x: touch.clientX,
      y: touch.clientY,
      t: Date.now(),
      skip: ownsHorizontalGesture(e.target as Element, e.currentTarget),
    }
  }
  const onTouchEnd = (e: React.TouchEvent<HTMLElement>) => {
    const s = start.current
    start.current = null
    if (!enabled || !s || s.skip) return
    const touch = e.changedTouches[0]
    const dx = touch.clientX - s.x
    const dy = touch.clientY - s.y
    if (Date.now() - s.t > SWIPE_MAX_MS) return
    if (Math.abs(dx) < SWIPE_MIN_PX || Math.abs(dx) < Math.abs(dy) * 2) return
    // A leftward swipe moves forward in LTR (content slides in from the end).
    const forward = isRTL ? dx > 0 : dx < 0
    if (forward) onNext()
    else onPrev()
  }
  return enabled ? { onTouchStart, onTouchEnd } : {}
}

interface ReaderTopBarProps {
  course: any
  orgslug: string
  courseuuid: string
  activityName: string
  activityId: string
  trailData?: any
  /** Dark styling, for a video lesson. */
  dark: boolean
  /** Fade out (video playing, pointer idle). */
  idle: boolean
  /** The lesson's tools (contents, notes, Ask AI). */
  actions?: React.ReactNode
}

/**
 * The lesson page's only header: the way back to the course, where you are,
 * the lesson's tools and full screen. Course progress runs along its bottom
 * edge.
 */
export function ReaderTopBar({ course, orgslug, courseuuid, activityName, activityId, trailData, dark, idle, actions }: ReaderTopBarProps) {
  const { t } = useTranslation()
  const model = useCourseProgress({ course, trailData, orgslug, currentActivityId: activityId })
  const fullscreen = useFullscreen()
  const fullscreenLabel = fullscreen.active
    ? t('activities.reader.exit_full_screen', 'Exit full screen')
    : t('activities.reader.full_screen', 'Full screen')
  const iconButton = `lh-press grid size-11 shrink-0 place-items-center rounded-full transition-colors focus-visible:outline-none focus-visible:ring-2 ${
    dark ? 'text-white/85 hover:bg-white/10 focus-visible:ring-white/40' : 'text-neutral-600 hover:bg-neutral-100 focus-visible:ring-[var(--stti-cobalt)]'
  }`

  return (
    <header
      className={`lh-reader-topbar sticky top-0 border-b transition-opacity duration-500 motion-reduce:transition-none ${
        idle ? 'opacity-0 hover:opacity-100 focus-within:opacity-100' : 'opacity-100'
      } ${dark ? 'border-white/[0.06] bg-[#0b0b0c] text-white' : 'border-neutral-100 bg-white text-neutral-900'}`}
      style={{ zIndex: 'var(--z-nav)', paddingTop: 'var(--lh-safe-top)' }}
    >
      <div className="mx-auto flex h-14 max-w-(--breakpoint-2xl) items-center gap-1 px-1 sm:gap-2 sm:px-4">
        <Link
          href={getUriWithOrg(orgslug, coursePath({ slug: course?.slug, course_uuid: courseuuid }))}
          className={iconButton}
          aria-label={t('course.back_to_course', 'Back to course')}
          title={t('course.back_to_course', 'Back to course')}
        >
          <ChevronLeft size={20} weight="bold" className="rtl:rotate-180" />
        </Link>
        <div className="flex min-w-0 flex-1 flex-col leading-tight">
          <span className="truncate text-sm font-semibold" dir="auto">{course?.name}</span>
          <span className={`truncate text-xs tabular-nums ${dark ? 'text-white/55' : 'text-neutral-500'}`}>
            {model.currentIndex >= 0
              ? t('activities.nav.position', { defaultValue: 'Activity {{current}} of {{total}}', current: model.currentIndex + 1, total: model.total })
              : activityName}
          </span>
        </div>
        {actions}
        {fullscreen.supported && (
          <ShortcutHint label={fullscreenLabel} keys="f">
            <button type="button" onClick={fullscreen.toggle} aria-label={fullscreenLabel} aria-pressed={fullscreen.active} className={iconButton}>
              {fullscreen.active ? <ArrowsIn size={18} weight="bold" /> : <ArrowsOut size={18} weight="bold" />}
            </button>
          </ShortcutHint>
        )}
      </div>
      <div className={`absolute inset-x-0 -bottom-px h-[2px] ${dark ? 'bg-white/[0.06]' : 'bg-transparent'}`}>
        <div className="lh-t-progress h-full bg-[var(--stti-cobalt)] transition-[width] duration-500 ease-out" style={{ width: `${model.percent}%` }} />
      </div>
    </header>
  )
}
