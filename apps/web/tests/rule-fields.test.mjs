import { describe, expect, test } from 'bun:test'
import { groupToSave, toInput } from '../components/Dashboard/Rules/ruleFields'

describe('saving a group of rules', () => {
  test('an emptied input is removed so it is inherited again, and unshown settings are kept', () => {
    const fields = [
      { name: 'pass_mark', type: 'number', min: 0, max: 100 },
      { name: 'allow_late', type: 'boolean' },
    ]
    const stored = { pass_mark: 60, weights: { quiz: 40 } }

    const saved = groupToSave(fields, stored, { pass_mark: '', allow_late: 'false' })

    expect(saved).toEqual({ allow_late: false, weights: { quiz: 40 } })
  })

  test('a stored false shows as false, not as inherited', () => {
    expect(toInput({ name: 'allow_late', type: 'boolean' }, false)).toBe('false')
    expect(toInput({ name: 'allow_late', type: 'boolean' }, undefined)).toBe('')
  })
})
