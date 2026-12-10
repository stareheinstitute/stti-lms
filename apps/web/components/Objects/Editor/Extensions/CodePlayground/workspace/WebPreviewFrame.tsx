'use client'
/*
 The learner's page, shown like a small browser. The frame is sandboxed with
 scripts only (no same-origin), so exercise code can't reach the session.
*/
import React, { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { ArrowClockwise } from '@/lib/icons'
import { cn } from '@/lib/utils'
import { PaneButton } from './CodeWorkspace'

export default function WebPreviewFrame({ page, className, actions }: { page: string; className?: string; actions?: React.ReactNode }) {
  const { t } = useTranslation()
  const [reloads, setReloads] = useState(0)
  return (
    <div className={cn('flex min-h-0 flex-col', className)}>
      <div className="flex shrink-0 items-center gap-1 border-b border-neutral-200 bg-neutral-50 py-1 pe-1 ps-1" dir="ltr">
        <PaneButton label={t('activities.workspace.reload', 'Reload preview')} onClick={() => setReloads((n) => n + 1)}>
          <ArrowClockwise size={16} />
        </PaneButton>
        <span className="min-w-0 flex-1 truncate rounded-full bg-neutral-200/60 px-3 py-1.5 font-mono text-[12px] text-neutral-600">index.html</span>
        {actions}
      </div>
      <iframe
        key={reloads}
        title={t('activities.workspace.preview', 'Preview')}
        sandbox="allow-scripts"
        srcDoc={page}
        // A web page is white unless it says otherwise, whatever the app's theme.
        style={{ background: '#fff', colorScheme: 'light' }}
        className="min-h-0 w-full flex-1 border-0"
      />
    </div>
  )
}
