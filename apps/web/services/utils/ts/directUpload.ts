import { getAPIUrl } from '@services/config/config'

/**
 * The API accepts only a few megabytes per request when it runs serverless, so
 * larger files go straight to storage. The form that reaches the API then names
 * the upload ticket in place of the file.
 */
const MAX_BYTES_THROUGH_API = 4 * 1024 * 1024
const FIELD_PREFIX = 'direct_upload__'

type Progress = (_percent: number) => void

/** Largest files first, until what is left fits in one API request. */
function filesToSendDirectly(form: FormData): [string, File][] {
  const files = Array.from(form.entries())
    .filter((entry): entry is [string, File] => entry[1] instanceof File)
    .sort((a, b) => b[1].size - a[1].size)
  let remaining = files.reduce((total, [, file]) => total + file.size, 0)
  return files.filter(([, file]) => {
    if (remaining <= MAX_BYTES_THROUGH_API) return false
    remaining -= file.size
    return true
  })
}

function putToStorage(url: string, file: File, mime: string, onProgress?: Progress, signal?: AbortSignal) {
  return new Promise<void>((resolve, reject) => {
    if (signal?.aborted) return reject(new Error('Upload cancelled.'))
    const xhr = new XMLHttpRequest()
    xhr.open('PUT', url)
    xhr.setRequestHeader('Content-Type', mime)
    signal?.addEventListener('abort', () => xhr.abort(), { once: true })
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) onProgress?.(Math.round((e.loaded / e.total) * 100))
    }
    xhr.onload = () =>
      xhr.status >= 200 && xhr.status < 300
        ? resolve()
        : reject(new Error(`Upload failed (HTTP ${xhr.status})`))
    xhr.onerror = () => reject(new Error('Upload failed. Please check your connection and try again.'))
    xhr.onabort = () => reject(new Error('Upload cancelled.'))
    xhr.send(file)
  })
}

/**
 * Return the form to send to the API. Small forms come back unchanged, and so
 * does any form when the server has no direct upload (local file storage).
 */
export async function sendLargeFilesDirectly(
  form: FormData,
  access_token: string,
  onProgress?: Progress,
  signal?: AbortSignal
): Promise<FormData> {
  const large = filesToSendDirectly(form)
  if (large.length === 0) return form

  const ticketIds = new Map<File, string>()
  for (const [, file] of large) {
    const mime = file.type || 'application/octet-stream'
    const res = await fetch(`${getAPIUrl()}uploads/tickets`, {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${access_token}` },
      body: JSON.stringify({ filename: file.name, size: file.size, mime }),
      signal,
    })
    if (res.status === 409) return form
    const ticket = await res.json().catch(() => ({}))
    if (!res.ok) {
      const message = typeof ticket.detail === 'string' ? ticket.detail : `Upload failed (HTTP ${res.status})`
      throw Object.assign(new Error(message), { status: res.status })
    }
    await putToStorage(ticket.url, file, mime, onProgress, signal)
    ticketIds.set(file, ticket.ticket_id)
  }

  const slim = new FormData()
  for (const [name, value] of Array.from(form.entries())) {
    const ticketId = value instanceof File ? ticketIds.get(value) : undefined
    if (ticketId) slim.append(FIELD_PREFIX + name, ticketId)
    else slim.append(name, value)
  }
  return slim
}
