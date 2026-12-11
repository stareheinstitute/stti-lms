import type { ClassStatus } from '@services/classes/classes'

export const STATUS_TONES: Record<ClassStatus, 'neutral' | 'teal'> = {
  draft: 'neutral',
  open: 'teal',
  running: 'teal',
  completed: 'neutral',
  archived: 'neutral',
}
