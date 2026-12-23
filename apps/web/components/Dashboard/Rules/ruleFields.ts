/**
 * The settings staff can change, mirroring the typed models in
 * apps/api/src/services/rules/settings.py. Labels live in the locale files
 * under classes_area.rules.
 */
export type RuleField =
  | { name: string; type: 'boolean' }
  | { name: string; type: 'number'; min: number; max: number }
  | { name: string; type: 'choice'; options: string[] }
  | { name: string; type: 'text' }
  | { name: string; type: 'datetime' }

const percent = (name: string): RuleField => ({ name, type: 'number', min: 0, max: 100 })
const toggle = (name: string): RuleField => ({ name, type: 'boolean' })

export const RULE_GROUPS: Record<string, RuleField[]> = {
  delivery: [toggle('live_classes'), { name: 'timezone', type: 'text' }],
  attendance: [
    { name: 'excused', type: 'choice', options: ['excluded', 'attended', 'absent'] },
    toggle('auto_mark'),
    toggle('rep_can_mark'),
  ],
  assessment: [
    percent('pass_mark'),
    { name: 'grade_scale', type: 'choice', options: ['percentage', 'letter', 'pass_fail'] },
    { name: 'ai_grading_mode', type: 'choice', options: ['off', 'suggest', 'automatic'] },
  ],
  late_work: [
    toggle('allow_late'),
    { name: 'grace_minutes', type: 'number', min: 0, max: 43200 },
    percent('penalty_percent_per_day'),
    percent('max_penalty_percent'),
  ],
  graduation: [
    percent('min_attendance_percent'),
    toggle('require_all_lessons'),
    toggle('require_checkpoints'),
    toggle('require_quizzes'),
    toggle('require_assignments'),
    toggle('require_final'),
    percent('min_overall_percent'),
    toggle('allow_early'),
  ],
  groups: [
    { name: 'min_size', type: 'number', min: 1, max: 500 },
    { name: 'max_size', type: 'number', min: 1, max: 500 },
  ],
  enrollment: [
    toggle('self_enroll'),
    { name: 'capacity', type: 'number', min: 1, max: 100000 },
    { name: 'opens_at', type: 'datetime' },
    { name: 'closes_at', type: 'datetime' },
  ],
  certificate: [toggle('enabled'), { name: 'signer_name', type: 'text' }],
}

/** A stored value as the text its input shows; "" means inherited. */
export function toInput(field: RuleField, value: unknown): string {
  if (value === undefined || value === null) return ''
  if (field.type === 'datetime') {
    const date = new Date(String(value))
    if (isNaN(date.getTime())) return ''
    const local = new Date(date.getTime() - date.getTimezoneOffset() * 60_000)
    return local.toISOString().slice(0, 16)
  }
  return String(value)
}

/**
 * What to store for a group: what it already set (including settings this form
 * does not show), with the form's edits applied. An emptied input is removed,
 * so it is inherited again.
 */
export function groupToSave(
  fields: RuleField[],
  stored: Record<string, unknown>,
  inputs: Record<string, string>
): Record<string, unknown> {
  const values = { ...stored }
  for (const field of fields) {
    const input = inputs[field.name]
    if (input === undefined) continue
    if (input === '') delete values[field.name]
    else if (field.type === 'boolean') values[field.name] = input === 'true'
    else if (field.type === 'number') values[field.name] = Number(input)
    else if (field.type === 'datetime') values[field.name] = new Date(input).toISOString()
    else values[field.name] = input
  }
  return values
}
