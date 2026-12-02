'use client'
import React from 'react'
import { ArrowsLeftRight, FileArchive } from '@phosphor-icons/react'
import { useTranslation } from 'react-i18next'
import { PlanLevel } from '@services/plans/plans'

interface ImportTypeSelectorProps {
  onSelectType: (type: 'sttihub' | 'lms') => void
  currentPlan: PlanLevel
}

function ImportTypeSelector({ onSelectType, currentPlan }: ImportTypeSelectorProps) {
  const { t } = useTranslation()

  return (
    <div className="min-w-[400px] md:min-w-[680px] py-2">
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        {/* STTI Hub Import Option */}
        <button
          onClick={() => onSelectType('sttihub')}
          className="group flex flex-col items-center p-6 rounded-xl border-2 border-gray-200 bg-white hover:border-black hover:shadow-lg transition-all duration-200"
        >
          <div className="w-14 h-14 rounded-full bg-blue-50 flex items-center justify-center mb-4 group-hover:bg-blue-100 transition-colors">
            <FileArchive size={28} className="text-blue-600" />
          </div>
          <h3 className="font-semibold text-gray-900 mb-1">
            {t('courses.import.sttihub_courses')}
          </h3>
          <p className="text-sm text-gray-500 text-center">
            {t('courses.import.sttihub_description')}
          </p>
        </button>

        {/* Other LMS Import Option */}
        <button
          type="button"
          onClick={() => onSelectType('lms')}
          className="group flex flex-col items-center p-6 rounded-xl border-2 border-gray-200 bg-white hover:border-black hover:shadow-lg transition-all duration-200"
        >
          <div className="w-14 h-14 rounded-full bg-violet-50 flex items-center justify-center mb-4 group-hover:bg-violet-100 transition-colors">
            <ArrowsLeftRight size={28} className="text-violet-600" />
          </div>
          <h3 className="font-semibold text-gray-900 mb-1">
            {t('courses.import.lms_courses')}
          </h3>
          <p className="text-sm text-gray-500 text-center">
            {t('courses.import.lms_description')}
          </p>
        </button>
      </div>
    </div>
  )
}

export default ImportTypeSelector
