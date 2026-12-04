import Image from 'next/image'
import lrnTextLogo from '@public/sttihub-wordmark.png'
import React from 'react'
import { useTranslation } from 'react-i18next'
import { useShowSttiHubBranding } from '@components/Hooks/useSttiHubBranding'
import { useMessaging } from '@components/Messaging/MessagingProvider'

function Watermark() {
    const { t } = useTranslation()

    const showWatermark = useShowSttiHubBranding()
    // The chat dock owns the bottom-right corner when it's on screen.
    const { enabled: messaging, token } = useMessaging()
    const besideDock = messaging && Boolean(token)
    if (!showWatermark) return null

    return (
        <div className={`fixed bottom-8 end-8 z-50 ${besideDock ? 'md:end-auto md:start-8' : ''}`}>
            <div className="flex items-center bg-white/80 backdrop-blur-lg text-gray-700 rounded-2xl p-2 light-shadow text-xs px-5 font-semibold space-x-2">
                <p>{t('common.made_with')}</p>
                <Image unoptimized src={lrnTextLogo} alt="logo" quality={100} width={95} />
            </div>
        </div>
    )
}

export default Watermark