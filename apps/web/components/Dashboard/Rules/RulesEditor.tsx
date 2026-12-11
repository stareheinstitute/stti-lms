'use client'
import React, { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { BTN_PRIMARY_SM, BTN_SECONDARY_SM, INPUT, SectionCard, SettingRow } from '@components/Dashboard/Shared/DashKit/DashKit'
import { useClassApi } from '@components/Dashboard/Classes/useClassApi'
import { RuleScope, Rules, getRules, saveRuleGroup } from '@services/classes/classes'
import { RULE_GROUPS, RuleField, groupToSave, toInput } from './ruleFields'

/**
 * One form per group of rules for an institute, course, path or class. A blank
 * field inherits, and says what it inherits.
 */
export default function RulesEditor({ scope, scopeKey }: { scope: RuleScope; scopeKey: string }) {
  const { token, ready } = useClassApi()
  const { data: rules } = useQuery({
    queryKey: ['classes-area', 'rules', scope, scopeKey],
    queryFn: () => getRules(scope, scopeKey, token),
    enabled: ready && !!scopeKey,
  })
  if (!rules) return <div className="h-40 animate-pulse rounded-2xl bg-neutral-100" />

  return (
    <div className="flex flex-col gap-4">
      {rules.editable_groups.filter((group) => RULE_GROUPS[group]).map((group) => (
        // Remounted when the stored values change, so the form shows them.
        <GroupForm key={`${scopeKey}:${group}:${JSON.stringify(rules.own[group] ?? {})}`} scope={scope} scopeKey={scopeKey} group={group} rules={rules} />
      ))}
    </div>
  )
}

function GroupForm({ scope, scopeKey, group, rules }: { scope: RuleScope; scopeKey: string; group: string; rules: Rules }) {
  const { t } = useTranslation()
  const { token, busy, change } = useClassApi()
  const fields = RULE_GROUPS[group]
  const own = rules.own[group] ?? {}
  const [inputs, setInputs] = useState<Record<string, string>>(() =>
    Object.fromEntries(fields.map((f) => [f.name, toInput(f, own[f.name])]))
  )
  const edited = fields.some((f) => inputs[f.name] !== toInput(f, own[f.name]))
  const save = (values: object) => change(() => saveRuleGroup(scope, scopeKey, group, values, token), t('classes_area.saved'))

  const shown = (field: RuleField, value: unknown) => {
    if (value === null || value === undefined || value === '') return t('classes_area.rules.none')
    if (field.type === 'boolean') return value ? t('classes_area.yes') : t('classes_area.no')
    if (field.type === 'choice') return t(`classes_area.rules.options.${value}`)
    if (field.type === 'datetime') return new Date(String(value)).toLocaleString()
    return String(value)
  }

  const control = (field: RuleField) => {
    const inherited = t('classes_area.rules.inherited', { value: shown(field, rules.inherited[group]?.[field.name]) })
    const common = {
      id: `${group}-${field.name}`,
      'aria-label': t(`classes_area.rules.fields.${field.name}`),
      className: `${INPUT} w-full sm:w-72`,
      value: inputs[field.name],
      onChange: (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
        setInputs({ ...inputs, [field.name]: e.target.value }),
    }
    if (field.type === 'boolean' || field.type === 'choice') {
      const options = field.type === 'boolean' ? ['true', 'false'] : field.options
      return (
        <select {...common}>
          <option value="">{inherited}</option>
          {options.map((option) => (
            <option key={option} value={option}>
              {shown(field, field.type === 'boolean' ? option === 'true' : option)}
            </option>
          ))}
        </select>
      )
    }
    if (field.type === 'number') return <input {...common} type="number" min={field.min} max={field.max} placeholder={inherited} />
    if (field.type === 'datetime') return <input {...common} type="datetime-local" title={inherited} />
    return <input {...common} type="text" placeholder={inherited} />
  }

  return (
    <SectionCard title={t(`classes_area.rules.groups.${group}`)}>
      <div className="divide-y divide-neutral-100">
        {fields.map((field) => (
          <SettingRow key={field.name} stackOnMobile title={t(`classes_area.rules.fields.${field.name}`)} control={control(field)} />
        ))}
      </div>
      <div className="mt-4 flex justify-end gap-2">
        {Object.keys(own).length > 0 && (
          <button type="button" disabled={busy} onClick={() => save({})} className={BTN_SECONDARY_SM}>
            {t('classes_area.rules.inherit_all')}
          </button>
        )}
        <button type="button" disabled={busy || !edited} onClick={() => save(groupToSave(fields, own, inputs))} className={BTN_PRIMARY_SM}>
          {t('classes_area.save')}
        </button>
      </div>
    </SectionCard>
  )
}
