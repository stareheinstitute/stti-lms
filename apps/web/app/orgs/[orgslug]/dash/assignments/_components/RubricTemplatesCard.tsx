'use client'

import React from 'react'
import toast from 'react-hot-toast'
import { useTranslation } from 'react-i18next'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Plus, Trash } from '@/lib/icons'
import { Button, INPUT, SectionCard } from '@components/Dashboard/Shared/DashKit/DashKit'
import { queryKeys } from '@/lib/query/keys'
import { asArray } from '@services/utils/ts/requests'
import {
  createRubricTemplate,
  deleteRubricTemplate,
  listRubricTemplates,
  type RubricCriterion,
  type RubricTemplate,
} from '@services/assessment/grading'

type Props = {
  orgId: number
  accessToken: string
  /** Called with the template's text; the caller copies it onto the assignment. */
  onApply: (instructions: string) => void
}

const BLANK_CRITERION: RubricCriterion = { name: '', points: 10, description: '' }

/**
 * Reusable grading criteria. Applying one copies its text into this
 * assignment's AI grading instructions, so later edits to the template never
 * change work that was already graded.
 */
export default function RubricTemplatesCard({ orgId, accessToken, onApply }: Props) {
  const { t } = useTranslation()
  const queryClient = useQueryClient()
  const [creating, setCreating] = React.useState(false)
  const [name, setName] = React.useState('')
  const [criteria, setCriteria] = React.useState<RubricCriterion[]>([{ ...BLANK_CRITERION }])

  const { data: templates } = useQuery({
    queryKey: queryKeys.assessment.rubrics(orgId),
    queryFn: async () => asArray<RubricTemplate>((await listRubricTemplates(orgId, accessToken)).data),
    enabled: !!orgId && !!accessToken,
    staleTime: 60_000,
  })

  const refresh = () => queryClient.invalidateQueries({ queryKey: queryKeys.assessment.rubrics(orgId) })
  const readyToSave = name.trim() !== '' && criteria.every((c) => c.name.trim() !== '' && c.points > 0)

  const save = async () => {
    const res = await createRubricTemplate(orgId, { name: name.trim(), criteria }, accessToken)
    if (!res.success) {
      toast.error(t('assessment.rubrics.save_error', "The template couldn't be saved."))
      return
    }
    setCreating(false)
    setName('')
    setCriteria([{ ...BLANK_CRITERION }])
    refresh()
  }

  const remove = async (template: RubricTemplate) => {
    const res = await deleteRubricTemplate(template.id, accessToken)
    if (res.success) refresh()
    else toast.error(t('assessment.rubrics.delete_error', "The template couldn't be deleted."))
  }

  const changeCriterion = (index: number, patch: Partial<RubricCriterion>) =>
    setCriteria(criteria.map((c, i) => (i === index ? { ...c, ...patch } : c)))

  return (
    <SectionCard
      title={t('assessment.rubrics.title', 'Rubric templates')}
      description={t('assessment.rubrics.description', 'Save grading criteria once and reuse them. Applying a template copies its text into the instructions above.')}
      bodyClassName='p-5 flex flex-col gap-3'
      actions={
        !creating && (
          <Button size='sm' icon={<Plus size={14} />} onClick={() => setCreating(true)}>
            {t('assessment.rubrics.new', 'New template')}
          </Button>
        )
      }
    >
      {(templates ?? []).length === 0 && !creating && (
        <p className='text-sm text-neutral-500'>{t('assessment.rubrics.empty', 'No templates yet.')}</p>
      )}
      {(templates ?? []).map((template) => (
        <div key={template.id} className='flex items-start justify-between gap-3 rounded-xl bg-neutral-50 p-3' data-testid='rubric-template'>
          <div className='min-w-0'>
            <div className='text-sm font-semibold text-neutral-900' dir='auto'>{template.name}</div>
            <div className='mt-0.5 text-xs text-neutral-500'>
              {template.criteria.map((c) => `${c.name} (${c.points})`).join(' · ')}
            </div>
          </div>
          <div className='flex shrink-0 gap-2'>
            <Button size='sm' onClick={() => onApply(template.instructions)}>
              {t('assessment.rubrics.apply', 'Apply')}
            </Button>
            <Button size='sm' variant='ghost' aria-label={t('assessment.rubrics.delete', 'Delete')} onClick={() => remove(template)}>
              <Trash size={14} />
            </Button>
          </div>
        </div>
      ))}
      {creating && (
        <div className='flex flex-col gap-3 rounded-xl ring-1 ring-inset ring-neutral-200 p-3'>
          <input
            className={INPUT}
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder={t('assessment.rubrics.name_placeholder', 'Template name, e.g. HTML mini project')}
            aria-label={t('assessment.rubrics.name_placeholder', 'Template name, e.g. HTML mini project')}
          />
          {criteria.map((criterion, index) => (
            <div key={index} className='grid grid-cols-[1fr_5rem_auto] items-start gap-2'>
              <div className='flex flex-col gap-1'>
                <input
                  className={INPUT}
                  value={criterion.name}
                  onChange={(e) => changeCriterion(index, { name: e.target.value })}
                  placeholder={t('assessment.rubrics.criterion_name', 'Criterion')}
                  aria-label={t('assessment.rubrics.criterion_name', 'Criterion')}
                />
                <input
                  className={INPUT}
                  value={criterion.description}
                  onChange={(e) => changeCriterion(index, { description: e.target.value })}
                  placeholder={t('assessment.rubrics.criterion_description', 'What earns full points (optional)')}
                  aria-label={t('assessment.rubrics.criterion_description', 'What earns full points (optional)')}
                />
              </div>
              <input
                type='number'
                min={1}
                className={`${INPUT} text-center`}
                value={criterion.points}
                onChange={(e) => changeCriterion(index, { points: Number(e.target.value) })}
                aria-label={t('assessment.rubrics.points', 'Points')}
              />
              <Button
                size='sm'
                variant='ghost'
                aria-label={t('assessment.rubrics.remove_criterion', 'Remove criterion')}
                disabled={criteria.length === 1}
                onClick={() => setCriteria(criteria.filter((_, i) => i !== index))}
              >
                <Trash size={14} />
              </Button>
            </div>
          ))}
          <div className='flex flex-wrap justify-between gap-2'>
            <Button size='sm' icon={<Plus size={14} />} onClick={() => setCriteria([...criteria, { ...BLANK_CRITERION }])}>
              {t('assessment.rubrics.add_criterion', 'Add criterion')}
            </Button>
            <div className='flex gap-2'>
              <Button size='sm' variant='ghost' onClick={() => setCreating(false)}>
                {t('assessment.rubrics.cancel', 'Cancel')}
              </Button>
              <Button size='sm' variant='primary' disabled={!readyToSave} onClick={save}>
                {t('assessment.rubrics.save', 'Save template')}
              </Button>
            </div>
          </div>
        </div>
      )}
    </SectionCard>
  )
}
