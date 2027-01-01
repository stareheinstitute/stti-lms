'use client'
import React from 'react'
import Link from 'next/link'
import { useTranslation } from 'react-i18next'
import { Chip, ChipTone } from '@components/Dashboard/Shared/DashKit/DashKit'
import { GraduationStage, StudentChecklist } from '@services/graduation/graduation'

const STAGE_TONE: Record<GraduationStage, ChipTone> = {
  certified: 'emerald', revoked: 'rose', ready: 'emerald', waiting_for_class_end: 'sky', in_progress: 'amber',
}

/**
 * A student's progress towards graduating: each rule, whether it is met, and for
 * an unmet one what is still missing. Once certified, the certificate's own page
 * (one per certificate, so each can be shared on its own) is a link away.
 */
export default function Checklist({ checklist, certificateHref }: { checklist: StudentChecklist; certificateHref?: (certificateUuid: string) => string }) {
  const { t } = useTranslation()
  const certificate = checklist.certificate
  return (
    <div data-testid="graduation-checklist">
      <div className="flex flex-wrap items-center gap-2">
        <Chip tone={STAGE_TONE[checklist.stage]}>{t(`graduation.stage.${checklist.stage}`)}</Chip>
        {certificate && certificateHref && (
          <Link href={certificateHref(certificate.certificate_uuid)} className="text-sm font-semibold text-neutral-900 underline">
            {t('graduation.view_certificate', 'Open your certificate')}
          </Link>
        )}
      </div>
      {checklist.stage === 'waiting_for_class_end' && (
        <p className="mt-2 text-sm text-neutral-600">
          {t('graduation.waiting_hint', 'You have met every requirement. Your certificate is issued when the class ends.')}
        </p>
      )}
      {checklist.stage === 'revoked' && (
        <p className="mt-2 text-sm text-rose-700">
          {t('graduation.revoked_hint', 'This certificate was withdrawn. Ask your teacher or administrator about it.')}
        </p>
      )}
      <ul className="mt-3 divide-y divide-neutral-100">
        {checklist.items.map((item) => (
          <li key={item.key} className="flex items-start gap-3 py-2 text-sm">
            <span aria-hidden className={`mt-0.5 inline-block size-4 shrink-0 rounded-full ${item.met ? 'bg-emerald-500' : 'ring-2 ring-inset ring-neutral-300'}`} />
            <span className="min-w-0 flex-1">
              <span className={`block font-semibold ${item.met ? 'text-neutral-900' : 'text-neutral-700'}`} dir="auto">{item.label}</span>
              <span className="block text-xs text-neutral-500" dir="auto">{item.detail}</span>
            </span>
            <span className="sr-only">{item.met ? t('graduation.met', 'Done') : t('graduation.not_met', 'Not done yet')}</span>
          </li>
        ))}
      </ul>
    </div>
  )
}
