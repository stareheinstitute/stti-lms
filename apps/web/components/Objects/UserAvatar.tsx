import React, { useEffect, useState } from 'react'
import { getUriWithOrg } from '@services/config/config'
import { useParams } from 'next/navigation'
import { useTranslation } from 'react-i18next'
import { getUserAvatarMediaDirectory } from '@services/media/media'
import { useLHSession } from '@components/Contexts/LHSessionContext'
import UserProfilePopup from './UserProfilePopup'
import useAdminStatus from '@components/Hooks/useAdminStatus'
import { defaultAvatar } from '@/lib/avatars/defaultAvatar'
import { getUserByUsername, getUser } from '@services/users/users'

type UserAvatarProps = {
  width?: number
  avatar_url?: string
  use_with_session?: boolean
  rounded?: 'rounded-md' | 'rounded-xl' | 'rounded-lg' | 'rounded-full' | 'rounded'
  border?: 'border-2' | 'border-4' | 'border-8'
  borderColor?: string
  predefined_avatar?: 'ai' | 'empty'
  backgroundColor?: 'bg-white' | 'bg-gray-100'
  showProfilePopup?: boolean
  userId?: string
  username?: string
  shadow?: string
  /** Whether the person shown is staff, when the caller knows their role. */
  staff?: boolean
}

function UserAvatar(props: UserAvatarProps) {
  const { t } = useTranslation()
  const session = useLHSession() as any
  const access_token = session?.data?.tokens?.access_token
  const params = useParams() as any
  const [userData, setUserData] = useState<any>(null)
  const [erroredUrl, setErroredUrl] = useState<string | null>(null)
  const { isAdmin: viewerIsStaff } = useAdminStatus()

  // Only the signed-in person's role is known here; anyone else counts as a
  // student unless the caller says otherwise.
  const me = session?.data?.user
  const namesSomeone = Boolean(props.userId || props.username)
  const showsMe = namesSomeone
    ? (!!props.userId && String(me?.id) === props.userId) || (!!props.username && me?.username === props.username)
    : !props.avatar_url && !props.predefined_avatar
  const emptyAvatarUrl = getUriWithOrg(params.orgslug, defaultAvatar(props.staff ?? Boolean(showsMe && viewerIsStaff)))

  useEffect(() => {
    const fetchUserData = async () => {
      // Skip fetching if no access token (user not authenticated)
      if (!access_token) return
      // Skip fetching if avatar is already determined; the popup will fetch its own data
      if (props.avatar_url || props.predefined_avatar) return

      if (props.username) {
        try {
          const data = await getUserByUsername(props.username, access_token)
          setUserData(data)
        } catch (error) {
          console.error('Error fetching user by username:', error)
        }
      } else if (props.userId) {
        try {
          const data = await getUser(props.userId, access_token)
          setUserData(data)
        } catch (error) {
          console.error('Error fetching user by ID:', error)
        }
      }
    }

    fetchUserData()
  }, [props.username, props.userId, access_token, props.avatar_url, props.predefined_avatar])

  const isExternalUrl = (url: string): boolean => {
    return url.startsWith('http://') || url.startsWith('https://')
  }

  const extractExternalUrl = (url: string): string | null => {
    // Check if the URL contains an embedded external URL
    const matches = url.match(/avatars\/(https?:\/\/[^/]+.*$)/)
    if (matches && matches[1]) {
      return matches[1]
    }
    return null
  }

  const getAvatarUrl = (): string => {
    // If predefined avatar is specified
    if (props.predefined_avatar) {
      return props.predefined_avatar === 'ai' ? getUriWithOrg(params.orgslug, '/ai-mark.png') : emptyAvatarUrl
    }

    // If avatar_url prop is provided
    if (props.avatar_url) {
      // Check if it's a malformed URL (external URL processed through getUserAvatarMediaDirectory)
      const extractedUrl = extractExternalUrl(props.avatar_url)
      if (extractedUrl) {
        return extractedUrl
      }
      // If it's a direct external URL
      if (isExternalUrl(props.avatar_url)) {
        return props.avatar_url
      }
      // Otherwise use as is
      return props.avatar_url
    }

    // If we have user data from userId/username fetch
    if (userData?.avatar_image) {
      const avatarUrl = userData.avatar_image
      // If it's an external URL (e.g., from Google, Facebook, etc.), use it directly
      if (isExternalUrl(avatarUrl)) {
        return avatarUrl
      }
      // Otherwise, get the local avatar URL
      return getUserAvatarMediaDirectory(userData.user_uuid, avatarUrl)
    }

    // If a specific userId or username was requested but user has no avatar,
    // don't fall back to session avatar - use empty avatar instead
    if (props.userId || props.username) {
      return emptyAvatarUrl
    }

    // Only use session avatar when no specific user is requested
    if (session?.data?.user?.avatar_image) {
      const avatarUrl = session.data.user.avatar_image
      // If it's an external URL (e.g., from Google, Facebook, etc.), use it directly
      if (isExternalUrl(avatarUrl)) {
        return avatarUrl
      }
      // Otherwise, get the local avatar URL
      return getUserAvatarMediaDirectory(session.data.user.user_uuid, avatarUrl)
    }

    return emptyAvatarUrl
  }

  const resolvedAvatarUrl = getAvatarUrl()
  // Tracking the failed URL (rather than a boolean) resets automatically when
  // the resolved source changes, avoiding a setState-in-effect.
  const hasError = erroredUrl === resolvedAvatarUrl

  const size = props.width ?? 50

  const avatarImage = (
    <img
      alt={t('user.avatar_alt')}
      width={size}
      height={size}
      // Inline size: Tailwind can't compile w-[${size}px] built at runtime
      style={{ width: size, height: size }}
      src={hasError ? emptyAvatarUrl : resolvedAvatarUrl}
      onError={() => {
        // Fall back to the empty avatar placeholder when the image fails to load
        if (resolvedAvatarUrl !== emptyAvatarUrl) {
          setErroredUrl(resolvedAvatarUrl)
        }
      }}
      className={`
        ${props.avatar_url && session?.data?.user?.avatar_image ? '' : 'bg-gray-700'}
        ${props.border ? `border ${props.border}` : ''}
        ${props.borderColor ?? 'border-white'}
        ${props.backgroundColor ?? 'bg-gray-100'}
        ${props.shadow ?? 'shadow-md shadow-gray-300/45'}
        aspect-square
        shrink-0
        object-cover
        ${props.rounded ?? 'rounded-xl'}
      `}
    />
  )

  if (props.showProfilePopup && (props.userId || (userData?.id))) {
    return (
      <UserProfilePopup userId={props.userId || userData?.id}>
        {avatarImage}
      </UserProfilePopup>
    )
  }

  return avatarImage
}

export default UserAvatar
