'use client'
/*
 The learner's full-screen coding workspace: Lesson, Code and Output.

 Wide screens show the three side by side, and the code or output pane can be
 widened to the whole window. Narrow screens show one at a time behind a
 segmented control. All three stay mounted, so switching never loses the
 editor's cursor, scroll or undo history.

 Plain app surfaces: styles/dark.css repaints them when the app is in dark
 mode, so nothing here names a dark colour.

 This is layout only. What goes in each pane belongs to the caller.
*/
import React, { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { ArrowsIn, ArrowsOut, BookOpen, CaretLeft, X } from '@/lib/icons'
import { cn } from '@/lib/utils'
import { useLessonSteps, usePracticeClose } from '@components/Objects/Activities/Practice/PracticePopup'

export type WorkspacePane = 'lesson' | 'code' | 'output'

const PRIMARY =
  'lh-press inline-flex h-11 items-center justify-center rounded-lg bg-[var(--stti-cobalt)] px-6 text-[15px] font-semibold text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--stti-cobalt)] focus-visible:ring-offset-2'
const SECONDARY =
  'lh-press inline-flex h-11 items-center justify-center gap-1 rounded-lg border border-neutral-300 px-5 text-[15px] font-semibold text-neutral-800 hover:bg-neutral-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--stti-cobalt)]'

/** A square icon button for pane headers and toolbars. */
export function PaneButton({ label, onClick, children, className }: { label: string; onClick: () => void; children: React.ReactNode; className?: string }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={label}
      title={label}
      className={cn('lh-press grid size-10 shrink-0 place-items-center rounded-lg text-neutral-600 hover:bg-neutral-100 hover:text-neutral-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--stti-cobalt)]', className)}
    >
      {children}
    </button>
  )
}

interface CodeWorkspaceProps {
  title: string
  pane: WorkspacePane
  onPane: (_pane: WorkspacePane) => void
  lesson: React.ReactNode
  /** `expand` is the widen button, to place in the pane's own header. */
  code: (_expand: React.ReactNode) => React.ReactNode
  output: (_expand: React.ReactNode) => React.ReactNode
}

export default function CodeWorkspace({ title, pane, onPane, lesson, code, output }: CodeWorkspaceProps) {
  const { t } = useTranslation()
  const close = usePracticeClose()
  const steps = useLessonSteps()
  const [wide, setWide] = useState<'code' | 'output' | null>(null)

  const labels: Record<WorkspacePane, string> = {
    lesson: t('activities.workspace.lesson', 'Lesson'),
    code: t('activities.workspace.code', 'Code'),
    output: t('activities.workspace.output', 'Output'),
  }

  const expandButton = (which: 'code' | 'output') => (
    <PaneButton
      className="max-lg:hidden"
      label={wide === which ? t('activities.workspace.shrink', 'Show all panels') : t('activities.workspace.expand', 'Widen this panel')}
      onClick={() => setWide(wide === which ? null : which)}
    >
      {wide === which ? <ArrowsIn size={16} /> : <ArrowsOut size={16} />}
    </PaneButton>
  )

  const paneClass = (which: WorkspacePane) =>
    cn('flex min-h-0 min-w-0 flex-col', pane !== which && 'max-lg:hidden', wide && wide !== which && 'lg:hidden')

  // Phones: one clear way forward from wherever the learner is.
  const phoneAction =
    pane === 'lesson' ? { label: t('common.continue', 'Continue'), run: () => onPane('code') }
    : pane === 'output' ? { label: steps?.next ? t('common.continue', 'Continue') : t('activities.workspace.done', 'Done'), run: steps?.next ?? close }
    : null

  return (
    <div className="flex min-h-0 flex-1 flex-col bg-white text-neutral-900">
      <header className="flex shrink-0 items-center gap-2 border-b border-neutral-200 px-2 py-1.5">
        <PaneButton label={t('common.close', 'Close')} onClick={close}>
          <X size={18} weight="bold" />
        </PaneButton>
        <span className="font-[family-name:var(--font-stti-heading)] min-w-0 flex-1 truncate text-[15px] font-semibold text-neutral-900 max-lg:hidden">{title}</span>
        <div role="tablist" className="mx-auto flex rounded-full bg-neutral-100 p-0.5 lg:hidden">
          {(Object.keys(labels) as WorkspacePane[]).map((id) => (
            <button
              key={id}
              type="button"
              role="tab"
              aria-selected={pane === id}
              onClick={() => onPane(id)}
              className={cn('lh-press h-9 rounded-full px-4 text-[14px] font-semibold focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--stti-cobalt)]', pane === id ? 'bg-white text-[var(--stti-cobalt-ink)] shadow-sm' : 'text-neutral-600')}
            >
              {labels[id]}
            </button>
          ))}
        </div>
        {/* Balances the close button so the tabs sit in the middle. */}
        <span aria-hidden className="size-10 shrink-0 lg:hidden" />
      </header>

      <div className={cn('grid min-h-0 flex-1 grid-cols-1 grid-rows-1', !wide && 'lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)_minmax(0,6fr)]')}>
        <section aria-label={labels.lesson} className={cn(paneClass('lesson'), 'lg:border-e lg:border-neutral-200')}>
          <div className="flex shrink-0 items-center gap-2 border-b border-neutral-200 bg-neutral-50 px-5 py-2.5 text-[14px] font-semibold text-neutral-800">
            <BookOpen size={16} /> {labels.lesson}
          </div>
          <div className="lh-workspace-lesson min-h-0 flex-1 overflow-y-auto overscroll-contain">{lesson}</div>
        </section>
        <section aria-label={labels.code} className={cn(paneClass('code'), 'lg:border-e lg:border-neutral-200')}>
          {code(expandButton('code'))}
        </section>
        <section aria-label={labels.output} className={paneClass('output')}>
          {output(expandButton('output'))}
        </section>
      </div>

      {phoneAction && (
        <div className="shrink-0 border-t border-neutral-200 p-3 pb-[calc(0.75rem+var(--lh-safe-bottom))] lg:hidden">
          <button type="button" onClick={phoneAction.run} className={cn(PRIMARY, 'w-full')}>{phoneAction.label}</button>
        </div>
      )}

      {steps && (
        <footer className="grid shrink-0 grid-cols-[1fr_auto_1fr] items-center gap-3 border-t border-neutral-200 px-4 py-2 max-lg:hidden">
          <span />
          <span className="text-[14px] font-semibold tabular-nums text-neutral-600" dir="ltr">{steps.position}/{steps.total}</span>
          <div className="flex justify-end gap-2">
            {steps.back && (
              <button type="button" onClick={steps.back} className={SECONDARY}>
                <CaretLeft size={14} className="rtl:rotate-180" /> {t('common.back', 'Back')}
              </button>
            )}
            <button type="button" onClick={steps.next ?? close} className={PRIMARY}>
              {steps.next ? t('common.next', 'Next') : t('activities.workspace.done', 'Done')}
            </button>
          </div>
        </footer>
      )}
    </div>
  )
}
