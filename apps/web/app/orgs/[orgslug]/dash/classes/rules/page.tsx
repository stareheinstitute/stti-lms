'use client'
import React, { use, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { DashPageHeader, FieldLabel, INPUT } from '@components/Dashboard/Shared/DashKit/DashKit'
import MeetingServices from '@components/Dashboard/Classes/MeetingServices'
import RulesEditor from '@components/Dashboard/Rules/RulesEditor'
import useAdminStatus from '@components/Hooks/useAdminStatus'
import { useOrg } from '@components/Contexts/OrgContext'
import { useCourses } from '@/hooks/queries/useCourses'
import { usePaths } from '@/hooks/queries/usePaths'

/** Institute defaults, and what a course or path changes from them. */
export default function DefaultRulesPage(props: { params: Promise<{ orgslug: string }> }) {
  const { orgslug } = use(props.params)
  const { t } = useTranslation()
  const org = useOrg() as any
  const { isAdmin } = useAdminStatus()
  const { data: courses } = useCourses(orgslug)
  const { data: paths } = usePaths(org?.id)
  const [choice, setChoice] = useState('')
  const target = choice || (isAdmin ? 'org' : '')

  return (
    <div className="flex w-full min-w-0 flex-col gap-5 px-4 pb-10 sm:px-10">
      <DashPageHeader
        breadcrumbs={[
          { label: t('classes_area.classes.title'), href: '/dash/classes' },
          { label: t('classes_area.rules.title'), href: '/dash/classes/rules' },
        ]}
        title={t('classes_area.rules.title')}
        subtitle={t('classes_area.rules.subtitle')}
      />
      {isAdmin && org?.id && <MeetingServices orgId={org.id} />}
      <label className="max-w-md">
        <FieldLabel>{t('classes_area.rules.for')}</FieldLabel>
        <select className={INPUT} value={target} onChange={(e) => setChoice(e.target.value)}>
          {isAdmin ? <option value="org">{t('classes_area.rules.institute')}</option> : <option value="">{t('classes_area.choose')}</option>}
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
      {target === 'org' && org?.id && <RulesEditor scope="org" scopeKey={String(org.id)} />}
      {target.startsWith('course_') && <RulesEditor scope="course" scopeKey={target} />}
      {target.startsWith('path_') && <RulesEditor scope="path" scopeKey={target} />}
    </div>
  )
}
