'use client'
import React, { use, useState } from 'react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import {
  BTN_PRIMARY,
  BTN_SECONDARY,
  BTN_SECONDARY_SM,
  Chip,
  ConfirmDialog,
  DashPageHeader,
  SegmentedControl,
} from '@components/Dashboard/Shared/DashKit/DashKit'
import { useClassApi } from '@components/Dashboard/Classes/useClassApi'
import { STATUS_TONES } from '@components/Dashboard/Classes/statusTones'
import ClassStudents from '@components/Dashboard/Classes/ClassStudents'
import ClassTimetable from '@components/Dashboard/Classes/ClassTimetable'
import ClassGroups from '@components/Dashboard/Classes/ClassGroups'
import ClassGraduation from '@components/Dashboard/Classes/ClassGraduation'
import ClassPeople from '@components/Dashboard/Classes/ClassPeople'
import RulesEditor from '@components/Dashboard/Rules/RulesEditor'
import { NEXT_STATUSES, applyRulesToCurrent, deleteClass, getClass, setClassStatus } from '@services/classes/classes'

type Tab = 'students' | 'groups' | 'graduation' | 'people' | 'timetable' | 'rules'

export default function ClassPage(props: { params: Promise<{ classuuid: string }> }) {
  const { classuuid } = use(props.params)
  const { t } = useTranslation()
  const router = useRouter()
  const { token, busy, change, ready } = useClassApi()
  const [tab, setTab] = useState<Tab>('students')
  const [confirmingApply, setConfirmingApply] = useState(false)
  const { data: klass, error } = useQuery({
    queryKey: ['classes-area', 'class', classuuid],
    queryFn: () => getClass(classuuid, token),
    enabled: ready,
  })

  if (error) return <p className="px-10 py-10 text-sm text-neutral-500">{t('classes_area.classes.not_found')}</p>
  if (!klass) return <div className="m-10 h-40 animate-pulse rounded-2xl bg-neutral-100" />
  if (!klass.can_manage) return <p className="px-10 py-10 text-sm text-neutral-500">{t('classes_area.classes.staff_only')}</p>

  const remove = async () => {
    if ((await change(() => deleteClass(classuuid, token))) !== undefined) router.push('/dash/classes')
  }

  return (
    <div className="flex w-full min-w-0 flex-col gap-5 px-4 pb-10 sm:px-10">
      <DashPageHeader
        breadcrumbs={[
          { label: t('classes_area.classes.title'), href: '/dash/classes' },
          { label: klass.name, href: `/dash/classes/${classuuid}` },
        ]}
        title={klass.name}
        subtitle={[klass.target.name, klass.starts_on, klass.ends_on].filter(Boolean).join(' · ')}
        actions={
          <>
            <Chip tone={STATUS_TONES[klass.status]}>{t(`classes_area.status.${klass.status}`)}</Chip>
            {NEXT_STATUSES[klass.status].map((next, index) => (
              <button
                key={next}
                type="button"
                disabled={busy}
                onClick={() => change(() => setClassStatus(classuuid, next, token))}
                className={index === 0 ? BTN_PRIMARY : BTN_SECONDARY}
              >
                {t(`classes_area.move_to.${next}`)}
              </button>
            ))}
            <Link href={`/dash/classes/${classuuid}/attendance`} className={BTN_SECONDARY}>
              {t('attendance_area.title')}
            </Link>
            <Link href={`/dash/classes/${classuuid}/gradebook`} className={BTN_SECONDARY}>
              {t('insight.gradebook.page_title', 'Gradebook and insight')}
            </Link>
            {klass.students?.length === 0 && (
              <button type="button" disabled={busy} onClick={remove} className={BTN_SECONDARY}>
                {t('classes_area.remove')}
              </button>
            )}
          </>
        }
      />
      <SegmentedControl<Tab>
        value={tab}
        onChange={setTab}
        options={[
          { key: 'students', label: t('classes_area.tabs.students') },
          { key: 'groups', label: t('assessment.groups.tab', 'Groups') },
          { key: 'graduation', label: t('graduation.tab', 'Graduation') },
          { key: 'people', label: t('classes_area.tabs.people') },
          { key: 'timetable', label: t('classes_area.tabs.timetable') },
          { key: 'rules', label: t('classes_area.tabs.rules') },
        ]}
      />
      {tab === 'students' && <ClassStudents klass={klass} />}
      {tab === 'groups' && <ClassGroups klass={klass} />}
      {tab === 'graduation' && <ClassGraduation klass={klass} />}
      {tab === 'people' && <ClassPeople klass={klass} />}
      {tab === 'timetable' && <ClassTimetable klass={klass} />}
      {tab === 'rules' && (
        <>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="max-w-2xl text-sm text-neutral-500">{t('classes_area.rules.class_hint')}</p>
            <button type="button" onClick={() => setConfirmingApply(true)} className={BTN_SECONDARY_SM}>
              {t('classes_area.rules.apply')}
            </button>
          </div>
          <RulesEditor scope="class" scopeKey={classuuid} />
          <ConfirmDialog
            open={confirmingApply}
            onOpenChange={setConfirmingApply}
            tone="info"
            title={t('classes_area.rules.apply')}
            message={t('classes_area.rules.apply_confirm')}
            confirmLabel={t('classes_area.rules.apply')}
            onConfirm={() => change(() => applyRulesToCurrent(classuuid, token), t('classes_area.saved'))}
          />
        </>
      )}
    </div>
  )
}
