'use client'
import React, { use, useState } from 'react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { Chalkboard, Plus } from '@/lib/icons'
import {
  BTN_PRIMARY,
  BTN_SECONDARY,
  BTN_SECONDARY_SM,
  Chip,
  DashPageHeader,
  EmptyState,
  FieldLabel,
  INPUT,
  SectionCard,
} from '@components/Dashboard/Shared/DashKit/DashKit'
import useAdminStatus from '@components/Hooks/useAdminStatus'
import { useClassApi } from '@components/Dashboard/Classes/useClassApi'
import { STATUS_TONES } from '@components/Dashboard/Classes/statusTones'
import { useCourses } from '@/hooks/queries/useCourses'
import { usePaths } from '@/hooks/queries/usePaths'
import { Intake, changeIntake, createClass, createIntake, listClasses, listIntakes } from '@services/classes/classes'

export default function ClassesPage(props: { params: Promise<{ orgslug: string }> }) {
  const { orgslug } = use(props.params)
  const { t } = useTranslation()
  const { orgId, token, ready } = useClassApi()
  const { isAdmin } = useAdminStatus()
  const [creating, setCreating] = useState(false)
  const { data: classes, isLoading } = useQuery({
    queryKey: ['classes-area', 'classes', orgId],
    queryFn: () => listClasses(orgId, token),
    enabled: ready,
  })
  const { data: intakes } = useQuery({
    queryKey: ['classes-area', 'intakes', orgId],
    queryFn: () => listIntakes(orgId, token),
    enabled: ready,
  })
  const intakeName = (id: number | null) => intakes?.find((i) => i.id === id)?.name

  return (
    <div className="flex w-full min-w-0 flex-col gap-5 px-4 pb-10 sm:px-10">
      <DashPageHeader
        breadcrumbs={[{ label: t('classes_area.classes.title'), href: '/dash/classes' }]}
        title={t('classes_area.classes.title')}
        subtitle={t('classes_area.classes.subtitle')}
        actions={
          <>
            <Link href="/dash/classes/rules" className={BTN_SECONDARY}>{t('classes_area.rules.title')}</Link>
            <button type="button" onClick={() => setCreating(!creating)} className={BTN_PRIMARY}>
              <Plus size={16} />
              {t('classes_area.classes.new')}
            </button>
          </>
        }
      />

      {creating && <NewClassForm orgslug={orgslug} intakes={intakes ?? []} />}

      {!isLoading && classes?.length === 0 && (
        <EmptyState icon={<Chalkboard size={22} />} title={t('classes_area.classes.empty')} description={t('classes_area.classes.empty_hint')} />
      )}

      {!!classes?.length && (
        <ul className="divide-y divide-neutral-100 rounded-2xl bg-white nice-shadow">
          {classes.map((klass) => (
            <li key={klass.class_uuid}>
              <Link href={`/dash/classes/${klass.class_uuid}`} className="flex flex-wrap items-center gap-x-4 gap-y-1 px-5 py-4 hover:bg-neutral-50">
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-sm font-semibold text-neutral-900">{klass.name}</span>
                  <span className="block truncate text-xs text-neutral-500">
                    {[klass.target.name, intakeName(klass.intake_id)].filter(Boolean).join(' · ')}
                  </span>
                </span>
                <span className="text-xs text-neutral-500">{t('classes_area.classes.students', { count: klass.student_count })}</span>
                <Chip tone={STATUS_TONES[klass.status]}>{t(`classes_area.status.${klass.status}`)}</Chip>
              </Link>
            </li>
          ))}
        </ul>
      )}

      {isAdmin && <Intakes intakes={intakes ?? []} />}
    </div>
  )
}

function NewClassForm({ orgslug, intakes }: { orgslug: string; intakes: Intake[] }) {
  const { t } = useTranslation()
  const router = useRouter()
  const { orgId, token, busy, change } = useClassApi()
  const { data: courses } = useCourses(orgslug)
  const { data: paths } = usePaths(orgId)
  const [name, setName] = useState('')
  const [target, setTarget] = useState('')
  const [intake, setIntake] = useState('')
  const [startsOn, setStartsOn] = useState('')
  const [endsOn, setEndsOn] = useState('')

  const submit = async (event: React.FormEvent) => {
    event.preventDefault()
    const created = await change(() =>
      createClass(
        {
          org_id: orgId,
          name,
          ...(target.startsWith('path_') ? { path_uuid: target } : { course_uuid: target }),
          intake_id: intake ? Number(intake) : null,
          starts_on: startsOn || null,
          ends_on: endsOn || null,
        },
        token
      )
    )
    if (created) router.push(`/dash/classes/${created.class_uuid}`)
  }

  return (
    <SectionCard title={t('classes_area.classes.new')}>
      <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
        <label>
          <FieldLabel>{t('classes_area.classes.name')}</FieldLabel>
          <input required maxLength={120} className={INPUT} value={name} onChange={(e) => setName(e.target.value)} />
        </label>
        <label>
          <FieldLabel>{t('classes_area.classes.teaches')}</FieldLabel>
          <select required className={INPUT} value={target} onChange={(e) => setTarget(e.target.value)}>
            <option value="">{t('classes_area.choose')}</option>
            <optgroup label={t('courses.courses')}>
              {(Array.isArray(courses) ? courses : []).map((c: any) => (
                <option key={c.course_uuid} value={c.course_uuid}>{c.name}</option>
              ))}
            </optgroup>
            {!!paths?.length && (
              <optgroup label={t('paths.title')}>
                {paths.map((p) => (
                  <option key={p.path_uuid} value={p.path_uuid}>{p.name}</option>
                ))}
              </optgroup>
            )}
          </select>
        </label>
        <label>
          <FieldLabel>{t('classes_area.classes.intake')}</FieldLabel>
          <select className={INPUT} value={intake} onChange={(e) => setIntake(e.target.value)}>
            <option value="">{t('classes_area.rules.none')}</option>
            {intakes.filter((i) => !i.archived).map((i) => (
              <option key={i.id} value={i.id}>{i.name}</option>
            ))}
          </select>
        </label>
        <div className="grid grid-cols-2 gap-2">
          <label>
            <FieldLabel>{t('classes_area.classes.starts')}</FieldLabel>
            <input type="date" className={INPUT} value={startsOn} onChange={(e) => setStartsOn(e.target.value)} />
          </label>
          <label>
            <FieldLabel>{t('classes_area.classes.ends')}</FieldLabel>
            <input type="date" className={INPUT} value={endsOn} min={startsOn || undefined} onChange={(e) => setEndsOn(e.target.value)} />
          </label>
        </div>
        <div className="sm:col-span-2 flex justify-end">
          <button type="submit" disabled={busy} className={BTN_PRIMARY}>{t('classes_area.classes.create')}</button>
        </div>
      </form>
    </SectionCard>
  )
}

function Intakes({ intakes }: { intakes: Intake[] }) {
  const { t } = useTranslation()
  const { orgId, token, busy, change } = useClassApi()
  const [name, setName] = useState('')
  const [startsOn, setStartsOn] = useState('')

  const add = async (event: React.FormEvent) => {
    event.preventDefault()
    if (await change(() => createIntake(orgId, name, startsOn || null, token))) {
      setName('')
      setStartsOn('')
    }
  }

  return (
    <SectionCard title={t('classes_area.intakes.title')} description={t('classes_area.intakes.hint')}>
      <ul className="mb-3 divide-y divide-neutral-100">
        {intakes.map((intake) => (
          <li key={intake.id} className="flex items-center gap-3 py-2 text-sm">
            <span className="flex-1 font-medium text-neutral-900">{intake.name}</span>
            <span className="text-neutral-500">{intake.starts_on}</span>
            <button
              type="button"
              disabled={busy}
              onClick={() => change(() => changeIntake(intake.id, { archived: !intake.archived }, token))}
              className={BTN_SECONDARY_SM}
            >
              {intake.archived ? t('classes_area.restore') : t('classes_area.archive')}
            </button>
          </li>
        ))}
      </ul>
      <form onSubmit={add} className="flex flex-wrap gap-2">
        <input required maxLength={120} className={`${INPUT} flex-1`} value={name} onChange={(e) => setName(e.target.value)} placeholder={t('classes_area.intakes.placeholder')} aria-label={t('classes_area.intakes.placeholder')} />
        <input type="date" className={`${INPUT} w-44`} value={startsOn} onChange={(e) => setStartsOn(e.target.value)} aria-label={t('classes_area.classes.starts')} />
        <button type="submit" disabled={busy} className={BTN_SECONDARY}>{t('classes_area.add')}</button>
      </form>
    </SectionCard>
  )
}
