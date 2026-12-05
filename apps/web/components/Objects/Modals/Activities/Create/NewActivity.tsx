import React from 'react'
import {
  Browsers,
  PlayCircle,
  FileText,
  Backpack,
  MarkdownLogo,
  Globe,
  Package,
  Cube,
  VideoCamera,
  Lightning,
} from '@/lib/icons'
import { SiGoogledocs, SiGooglesheets, SiGoogleslides, SiGoogleforms, SiFigma, SiNotion, SiCanvas, SiLoom, SiMiro, SiYoutube, SiSpotify, SiAirtable, SiTypeform, SiDropbox, SiTrello } from '@icons-pack/react-simple-icons'
import dynamic from 'next/dynamic'
import DynamicCanvaModal from './NewActivityModal/DynamicActivityModal'
import MarkdownModal from './NewActivityModal/MarkdownActivityModal'
import EmbedModal from './NewActivityModal/EmbedActivityModal'
import VideoModal from './NewActivityModal/VideoActivityModal'
import DocumentPdfModal from './NewActivityModal/DocumentActivityModal'
import Assignment from './NewActivityModal/AssignmentActivityModal'
import ResourceModal from './NewActivityModal/ResourceActivityModal'
import { useOrg } from '@components/Contexts/OrgContext'
import { useTranslation } from 'react-i18next'
import type { PlanLevel } from '@services/plans/plans'

const EMBED_SERVICES = [
  { Icon: SiGoogledocs, color: '#4285F4' },
  { Icon: SiFigma, color: '#F24E1E' },
  { Icon: SiYoutube, color: '#FF0000' },
  { Icon: SiNotion, color: '#000000' },
  { Icon: SiCanvas, color: '#00C4CC' },
  { Icon: SiGooglesheets, color: '#34A853' },
  { Icon: SiLoom, color: '#625DF5' },
  { Icon: SiMiro, color: '#050038' },
  { Icon: SiSpotify, color: '#1DB954' },
  { Icon: SiGoogleslides, color: '#FBBC04' },
  { Icon: SiAirtable, color: '#18BFFF' },
  { Icon: SiTypeform, color: '#262627' },
  { Icon: SiTrello, color: '#0052CC' },
  { Icon: SiDropbox, color: '#0061FF' },
  { Icon: SiGoogleforms, color: '#7248B9' },
]

const EmbedServicesIcon = () => (
  <div className="overflow-hidden pointer-events-none" style={{ height: 38 }}>
    <div
      className="flex items-center gap-5"
      style={{
        animation: 'embed-icons-scroll 40s linear infinite',
        width: 'max-content',
        height: 38,
      }}
    >
      {[...EMBED_SERVICES, ...EMBED_SERVICES].map((s, i) => (
        <div
          key={i}
          className="flex-shrink-0 rounded-full flex items-center justify-center bg-white nice-shadow"
          style={{ width: 30, height: 30 }}
        >
          <s.Icon size={14} color={s.color} />
        </div>
      ))}
    </div>
  </div>
)

export type ActivityTypeCard = {
  key: string
  icon: React.ElementType
  labelKey: string
  descriptionKey: string
  // Icon tile colours in the modal header.
  tone: string
  // The picker card: icon colour and background pattern.
  iconColor: string
  pattern: string
  patternSize?: string
  customIcon?: React.ComponentType
  // English fallbacks while a type's strings are not in every locale yet.
  labelDefault?: string
  descriptionDefault?: string
}

// One line each, so the picker tells teachers what they get before they click.
export const activityTypes: ActivityTypeCard[] = [
  {
    key: 'dynamic',
    icon: Browsers,
    labelKey: 'dashboard.courses.structure.activity.types.dynamic_page',
    descriptionKey: 'dashboard.courses.editor.activity_types.dynamic',
    tone: 'bg-sky-50 text-sky-600',
    iconColor: 'text-blue-400',
    pattern: `radial-gradient(circle, rgba(191,219,254,0.3) 1px, transparent 1px)`,
    patternSize: '12px 12px',
  },
  {
    key: 'video',
    icon: PlayCircle,
    labelKey: 'dashboard.courses.structure.activity.types.video',
    descriptionKey: 'dashboard.courses.editor.activity_types.video',
    tone: 'bg-violet-50 text-violet-600',
    iconColor: 'text-violet-400',
    pattern: `repeating-linear-gradient(-45deg, transparent, transparent 6px, rgba(196,181,253,0.25) 6px, rgba(196,181,253,0.25) 7px)`,
  },
  {
    key: 'documentpdf',
    icon: FileText,
    labelKey: 'dashboard.courses.structure.activity.types.document',
    descriptionKey: 'dashboard.courses.editor.activity_types.document',
    tone: 'bg-emerald-50 text-emerald-600',
    iconColor: 'text-emerald-400',
    pattern: `repeating-linear-gradient(0deg, transparent, transparent 8px, rgba(167,243,208,0.25) 8px, rgba(167,243,208,0.25) 9px), repeating-linear-gradient(90deg, transparent, transparent 8px, rgba(167,243,208,0.25) 8px, rgba(167,243,208,0.25) 9px)`,
  },
  {
    key: 'assignments',
    icon: Backpack,
    labelKey: 'dashboard.courses.structure.activity.types.assignments',
    descriptionKey: 'dashboard.courses.editor.activity_types.assignment',
    tone: 'bg-amber-50 text-amber-600',
    iconColor: 'text-amber-400',
    pattern: `repeating-linear-gradient(90deg, transparent, transparent 5px, rgba(253,230,138,0.25) 5px, rgba(253,230,138,0.25) 6px)`,
  },
  {
    key: 'markdown',
    icon: MarkdownLogo,
    labelKey: 'dashboard.courses.structure.activity.types.markdown',
    descriptionKey: 'dashboard.courses.editor.activity_types.markdown',
    tone: 'bg-rose-50 text-rose-600',
    iconColor: 'text-rose-400',
    pattern: `repeating-linear-gradient(45deg, transparent, transparent 6px, rgba(253,164,175,0.2) 6px, rgba(253,164,175,0.2) 7px), repeating-linear-gradient(-45deg, transparent, transparent 6px, rgba(253,164,175,0.2) 6px, rgba(253,164,175,0.2) 7px)`,
  },
  {
    key: 'embed',
    icon: Globe,
    labelKey: 'dashboard.courses.structure.activity.types.embed',
    descriptionKey: 'dashboard.courses.editor.activity_types.embed',
    tone: 'bg-cyan-50 text-cyan-600',
    iconColor: 'text-cyan-400',
    pattern: `radial-gradient(circle, rgba(165,243,252,0.4) 1px, transparent 1px)`,
    patternSize: '12px 12px',
    customIcon: EmbedServicesIcon,
  },
  {
    key: 'resource',
    icon: Cube,
    labelKey: 'dashboard.courses.structure.activity.types.resource',
    descriptionKey: 'dashboard.courses.editor.activity_types.resource',
    tone: 'bg-indigo-50 text-indigo-600',
    iconColor: 'text-indigo-400',
    pattern: `radial-gradient(circle, rgba(199,210,254,0.4) 1px, transparent 1px)`,
    patternSize: '12px 12px',
  },
]

export function getActivityType(key: string): ActivityTypeCard | undefined {
  return activityTypes.find((a) => a.key === key)
}

function NewActivityModal({
  closeModal,
  submitActivity,
  submitFileActivity,
  submitExternalVideo,
  chapterId,
  course,
  orgslug,
  selectedView,
  setSelectedView,
}: any) {
  const { t } = useTranslation()
  const org = useOrg() as any
  const visibleActivityTypes = activityTypes

  return (
    <>
      {selectedView === 'home' && (
        <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 w-full">
          {visibleActivityTypes.map((activity) => {
            const Icon = activity.icon
            const CustomIcon = activity.customIcon
            return (
              <button
                key={activity.key}
                type="button"
                onClick={() => setSelectedView(activity.key)}
                className="relative flex flex-col items-center justify-center rounded-xl nice-shadow hover:scale-[1.02] transition-all duration-200 ease-in-out cursor-pointer overflow-hidden h-32 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-neutral-900/20"
              >
                <div
                  className="absolute inset-0"
                  style={{
                    backgroundImage: activity.pattern,
                    backgroundSize: activity.patternSize || 'auto',
                  }}
                />
                <div className="relative flex flex-col items-center gap-3">
                  {CustomIcon ? (
                    <CustomIcon />
                  ) : (
                    <Icon size={32} weight="duotone" className={activity.iconColor} />
                  )}
                  <span className="inline-flex items-center text-xs font-medium text-gray-500 bg-white nice-shadow rounded-full px-3 py-1">
                    {activity.labelDefault ? t(activity.labelKey, activity.labelDefault) : t(activity.labelKey)}
                  </span>
                </div>
              </button>
            )
          })}
        </div>
      )}

      {selectedView !== 'home' && (
        <div>
          {selectedView === 'dynamic' && (
            <DynamicCanvaModal
              submitActivity={submitActivity}
              chapterId={chapterId}
              course={course}
            />
          )}

          {selectedView === 'video' && (
            <VideoModal
              submitFileActivity={submitFileActivity}
              submitExternalVideo={submitExternalVideo}
              chapterId={chapterId}
              course={course}
            />
          )}

          {selectedView === 'documentpdf' && (
            <DocumentPdfModal
              submitFileActivity={submitFileActivity}
              chapterId={chapterId}
              course={course}
            />
          )}

          {selectedView === 'assignments' && (
            <Assignment
              submitActivity={submitActivity}
              chapterId={chapterId}
              course={course}
              closeModal={closeModal}
            />
          )}

          {selectedView === 'markdown' && (
            <MarkdownModal
              submitActivity={submitActivity}
              chapterId={chapterId}
              course={course}
            />
          )}

          {selectedView === 'embed' && (
            <EmbedModal
              submitActivity={submitActivity}
              chapterId={chapterId}
              course={course}
            />
          )}

          {selectedView === 'resource' && (
            <ResourceModal
              submitActivity={submitActivity}
              chapterId={chapterId}
              course={course}
              orgslug={orgslug}
            />
          )}

        </div>
      )}
    </>
  )
}

export default NewActivityModal
