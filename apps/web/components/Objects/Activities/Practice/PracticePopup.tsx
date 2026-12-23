'use client'
/*
 Interactive blocks (quiz, fill the gaps, sort, scenarios…) inside a lesson.

 On the lesson page an interactive is one row with a Start button, so the page
 stays a page to study. The activity itself opens in a pop-up: full screen on a
 phone, a centred window elsewhere. It stays mounted while closed, so answers
 survive closing it.

 Only the lesson page turns this on (PracticePopupProvider). Everywhere else
 (editor, embeds) PracticePopup renders its children in place.

 A native <dialog> rather than a portal: the block stays where it is in the
 document, and the browser still puts it above everything, traps focus and
 makes the page behind inert. Anything the activity portals must therefore go
 into the open dialog, not document.body (see overlayRoot).
*/
import React from 'react'
import { useTranslation } from 'react-i18next'
import { X } from '@/lib/icons'

/** Where the learner is in the course, for pop-ups that fill the screen. */
export interface LessonSteps {
  /** 1-based position of this lesson among `total`. */
  position: number
  total: number
  /** Absent on the first lesson. */
  back?: () => void
  /** Absent when there is nothing after this lesson. */
  next?: () => void
}

const PracticePopupContext = React.createContext<{ steps?: LessonSteps } | null>(null)
const PracticeCloseContext = React.createContext<() => void>(() => {})

export function PracticePopupProvider({ steps, children }: { steps?: LessonSteps; children: React.ReactNode }) {
  return <PracticePopupContext.Provider value={{ steps }}>{children}</PracticePopupContext.Provider>
}

/** True on the lesson page, where interactives open as pop-ups. */
export const useInLessonPopups = () => React.useContext(PracticePopupContext) !== null
export const useLessonSteps = () => React.useContext(PracticePopupContext)?.steps
/** Closes the pop-up around the caller. */
export const usePracticeClose = () => React.useContext(PracticeCloseContext)

/** Where to portal a floating element so it shows above an open pop-up. */
export function overlayRoot(): HTMLElement {
  return document.querySelector<HTMLElement>('dialog.lh-practice-dialog[open]') ?? document.body
}

interface PracticePopupProps {
  title: string
  /** One line under the title on the lesson page. */
  detail?: string
  icon: React.ReactNode
  /** Fill the screen and let the children draw their own header and close button. */
  workspace?: boolean
  children: React.ReactNode
}

export function PracticePopup(props: PracticePopupProps) {
  if (!useInLessonPopups()) return <>{props.children}</>
  return <PracticeLauncher {...props} />
}

function PracticeLauncher({ title, detail, icon, workspace, children }: PracticePopupProps) {
  const { t } = useTranslation()
  const dialog = React.useRef<HTMLDialogElement>(null)
  const [started, setStarted] = React.useState(false)
  const name = title || t('activities.reader.practice', 'Practice')

  const open = () => {
    setStarted(true)
    dialog.current?.showModal()
    // Focus the window itself: otherwise the browser rings the close button.
    dialog.current?.focus()
  }
  const close = () => dialog.current?.close()

  return (
    <div className="lh-practice my-4" contentEditable={false}>
      <button
        type="button"
        onClick={open}
        aria-haspopup="dialog"
        className="lh-press flex w-full items-center gap-3 rounded-2xl border border-neutral-200 bg-white p-3 text-start transition-colors hover:border-neutral-300 hover:bg-neutral-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--stti-cobalt)] sm:gap-4 sm:p-4"
      >
        <span aria-hidden className="grid size-11 shrink-0 place-items-center rounded-xl bg-neutral-100 text-[var(--stti-cobalt-ink)] [&>svg]:size-5">
          {icon}
        </span>
        <span className="min-w-0 flex-1">
          <span className="block text-[15px] font-semibold leading-snug text-neutral-900 [overflow-wrap:anywhere]">{name}</span>
          <span className="mt-0.5 line-clamp-2 block text-[13px] leading-snug text-neutral-500">
            {detail || t('activities.reader.practice', 'Practice')}
          </span>
        </span>
        <span className="lh-t-btn inline-flex h-9 shrink-0 items-center rounded-full bg-[var(--stti-cobalt)] px-4 text-[13px] font-semibold text-white">
          {started ? t('activities.reader.reopen', 'Open') : t('activities.reader.start', 'Start')}
        </span>
      </button>

      <dialog
        ref={dialog}
        // Explicit, so page keyboard shortcuts stand down inside it.
        role="dialog"
        aria-label={name}
        tabIndex={-1}
        className={`lh-practice-dialog bg-white text-neutral-900 outline-none ${workspace ? 'lh-workspace' : ''}`}
        // The editor around us claims Escape before the dialog can.
        onKeyDown={(e) => {
          if (e.key !== 'Escape') return
          e.preventDefault()
          e.stopPropagation()
          // In a code editor Escape dismisses suggestions, not the whole window.
          if ((e.target as Element).closest?.('.cm-editor')) return
          close()
        }}
        // A click on the dimmed backdrop lands on the dialog element itself.
        onClick={(e) => {
          if (e.target === e.currentTarget) close()
        }}
      >
        {workspace ? (
          <PracticeCloseContext.Provider value={close}>{children}</PracticeCloseContext.Provider>
        ) : (
          <>
            <div className="flex shrink-0 items-center justify-between gap-3 border-b border-neutral-100 py-2 pe-2 ps-5">
              <span className="truncate text-[13px] font-semibold text-neutral-500">{t('activities.reader.practice', 'Practice')}</span>
              <button
                type="button"
                onClick={close}
                aria-label={t('common.close', 'Close')}
                className="lh-press grid size-11 shrink-0 place-items-center rounded-full text-neutral-600 transition-colors hover:bg-neutral-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--stti-cobalt)]"
              >
                <X size={18} weight="bold" />
              </button>
            </div>
            <div className="lh-practice-body">{children}</div>
          </>
        )}
      </dialog>
    </div>
  )
}
