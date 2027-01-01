import { getAPIUrl } from '@services/config/config'
import { RequestBodyWithAuthHeader, errorHandling } from '@services/utils/ts/requests'

/* Support tickets: a student's questions to administrators. */

async function api<T>(path: string, token: string | undefined, method = 'GET', body?: unknown): Promise<T> {
  const response = await fetch(`${getAPIUrl()}support/${path}`, RequestBodyWithAuthHeader(method, body ?? null, null, token))
  return errorHandling(response)
}

export type TicketStatus = 'open' | 'answered' | 'closed'

export interface TicketSummary {
  ticket_uuid: string
  subject: string
  status: TicketStatus
  student_id: number
  student: string
  created_at: string
  last_message_at: string
}

export interface TicketMessage {
  author: string
  from_staff: boolean
  body: string
  at: string
}

export interface TicketConversation extends TicketSummary {
  messages: TicketMessage[]
}

export const MAX_SUBJECT_CHARACTERS = 200
export const MAX_BODY_CHARACTERS = 5000

export const openTicket = (orgId: number, subject: string, body: string, token: string) =>
  api<{ ticket_uuid: string }>(`orgs/${orgId}/tickets`, token, 'POST', { subject, body })
export const getMyTickets = (orgId: number, token: string) => api<TicketSummary[]>(`orgs/${orgId}/tickets/mine`, token)
export const getQueue = (orgId: number, status: TicketStatus | '', token: string) =>
  api<{ tickets: TicketSummary[]; total: number }>(`orgs/${orgId}/tickets${status ? `?status=${status}` : ''}`, token)
export const getTicket = (ticketUuid: string, token: string) => api<TicketConversation>(`tickets/${ticketUuid}`, token)
export const replyToTicket = (ticketUuid: string, body: string, token: string) =>
  api<{ status: TicketStatus }>(`tickets/${ticketUuid}/replies`, token, 'POST', { body })
export const closeTicket = (ticketUuid: string, token: string) => api<{ status: TicketStatus }>(`tickets/${ticketUuid}/close`, token, 'POST')
