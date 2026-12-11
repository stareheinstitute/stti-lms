'use client'
import { useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import toast from 'react-hot-toast'
import { useTranslation } from 'react-i18next'
import { useOrg } from '@components/Contexts/OrgContext'
import { useLHSession } from '@components/Contexts/LHSessionContext'
import { getErrorMessage } from '@services/utils/ts/errorMessage'

/**
 * What every class, category and rules screen needs: the organization, the
 * token, and a way to make a change that refreshes the screen and reports a
 * refusal in the API's own words.
 */
export function useClassApi() {
  const org = useOrg() as any
  const session = useLHSession() as any
  const token = session?.data?.tokens?.access_token as string
  const queryClient = useQueryClient()
  const { t } = useTranslation()
  const [busy, setBusy] = useState(false)

  const change = async <T,>(work: () => Promise<T>, done?: string): Promise<T | undefined> => {
    setBusy(true)
    try {
      const result = await work()
      await queryClient.invalidateQueries({ queryKey: ['classes-area'] })
      if (done) toast.success(done)
      return result
    } catch (error: any) {
      toast.error(getErrorMessage(error?.detail, t('classes_area.error')))
      return undefined
    } finally {
      setBusy(false)
    }
  }

  return { org, orgId: org?.id as number, token, busy, change, ready: !!org?.id && !!token }
}
