'use client'
import { useAssignments } from '@components/Contexts/Assignments/AssignmentContext'
import { useAssignmentSubmission } from '@components/Contexts/Assignments/AssignmentSubmissionContext'
import {
  useAssignmentsTask,
  useAssignmentsTaskDispatch,
} from '@components/Contexts/Assignments/AssignmentsTaskContext'
import { useLHSession } from '@components/Contexts/LHSessionContext'
import AssignmentBoxUI from '@components/Objects/Activities/Assignment/AssignmentBoxUI'
import { answerInputClass, promptTextClass } from '@components/Objects/Activities/Assignment/assignmentUI'
import {
  getAssignmentTask,
  getAssignmentTaskSubmissionsMe,
  getAssignmentTaskSubmissionsUser,
  handleAssignmentTaskSubmission,
  updateAssignmentTask,
} from '@services/courses/assignments'
import { detailMessage } from '@services/utils/ts/requests'
import React, { useEffect, useState } from 'react'
import toast from 'react-hot-toast'
import { useTranslation } from 'react-i18next'
import { useQueryClient } from '@tanstack/react-query'
import { queryKeys } from '@/lib/query/keys'
import { applyManualGrade } from './applyManualGrade'

type TaskRepositoryObjectProps = {
  view: 'teacher' | 'student' | 'grading'
  assignmentTaskUUID?: string
  user_id?: string
  onGraded?: () => void
}

/**
 * A task whose answer is a link to a public GitHub repository.
 *
 * The learner only ever sends the link. The server reads the code (it never
 * runs it), pins the commit it read and grades that, so nothing the learner
 * types after handing in can change what was graded.
 */
function TaskRepositoryObject({ view, assignmentTaskUUID, user_id, onGraded }: TaskRepositoryObjectProps) {
  const { t } = useTranslation()
  const session = useLHSession() as any
  const access_token = session?.data?.tokens?.access_token
  const assignmentTaskState = useAssignmentsTask() as any
  const assignmentTaskStateHook = useAssignmentsTaskDispatch() as any
  const assignment = useAssignments() as any
  const queryClient = useQueryClient()
  const assignmentSubmission = useAssignmentSubmission() as any
  const handedIn =
    Array.isArray(assignmentSubmission) &&
    assignmentSubmission.length > 0 &&
    ['SUBMITTED', 'GRADED'].includes(assignmentSubmission[0].submission_status)

  const [prompt, setPrompt] = useState('')
  const [link, setLink] = useState('')
  const [savedLink, setSavedLink] = useState('')
  const [linkError, setLinkError] = useState('')
  const [userSubmission, setUserSubmission] = useState<any>(null)
  const [taskDefinition, setTaskDefinition] = useState<any>(null)
  const interactedRef = React.useRef(false)

  useEffect(() => {
    if (view === 'teacher') {
      /* eslint-disable-next-line react-hooks/set-state-in-effect */
      setPrompt(assignmentTaskState?.assignmentTask?.contents?.prompt ?? '')
    }
  }, [view, assignmentTaskState])

  useEffect(() => {
    if (!assignmentTaskUUID || view === 'teacher') return
    const assignmentUuid = assignment.assignment_object.assignment_uuid
    getAssignmentTask(assignmentTaskUUID, access_token).then((res) => {
      if (res.success) {
        setTaskDefinition(res.data)
        setPrompt(res.data?.contents?.prompt ?? '')
      }
    })
    const load =
      view === 'student'
        ? getAssignmentTaskSubmissionsMe(assignmentTaskUUID, assignmentUuid, access_token)
        : getAssignmentTaskSubmissionsUser(assignmentTaskUUID, user_id as string, assignmentUuid, access_token)
    load.then((res) => {
      if (!res.success || !res.data) return
      setUserSubmission(res.data)
      const saved = res.data.task_submission?.repository_url ?? ''
      setSavedLink(saved)
      if (!interactedRef.current) setLink(saved)
    })
  }, [view, assignmentTaskUUID, assignment, access_token, user_id])

  async function saveFC() {
    const taskUuid = assignmentTaskState?.assignmentTask?.assignment_task_uuid
    if (!taskUuid) return
    const res = await updateAssignmentTask(
      { contents: { prompt } },
      taskUuid,
      assignment.assignment_object.assignment_uuid,
      access_token
    )
    if (res.success) {
      assignmentTaskStateHook({ type: 'reload' })
      toast.success(t('dashboard.assignments.editor.toasts.task_updated'))
    } else {
      toast.error(t('dashboard.assignments.editor.toasts.task_update_error'))
    }
  }

  async function submitFC(opts?: { silent?: boolean }) {
    if (!assignmentTaskUUID) return true
    const res = await handleAssignmentTaskSubmission(
      {
        assignment_task_submission_uuid: userSubmission?.assignment_task_submission_uuid || null,
        task_submission: { repository_url: link.trim() },
        grade: 0,
        task_submission_grade_feedback: '',
      },
      assignmentTaskUUID,
      assignment.assignment_object.assignment_uuid,
      access_token
    )
    if (res.success) {
      setLinkError('')
      setUserSubmission(res.data)
      setSavedLink(link.trim())
      queryClient.setQueryData(
        queryKeys.assignments.taskSubmission(assignment.assignment_object.assignment_uuid),
        (prev: any) => (prev ? { ...prev, [assignmentTaskUUID]: res.data } : prev)
      )
      if (!opts?.silent) toast.success(t('dashboard.assignments.editor.toasts.task_saved'))
      return true
    }
    // The server says exactly what is wrong with the link while it can still be fixed.
    const message = detailMessage(res.data?.detail, t('assessment.repository.bad_link', 'Add a link to a public GitHub repository.'))
    setLinkError(message)
    if (!opts?.silent) toast.error(message)
    return 'blocked'
  }

  async function gradeCustomFC(grade: number, feedback?: string) {
    if (!userSubmission) return
    await applyManualGrade({
      grade,
      feedback,
      maxPoints: taskDefinition?.max_grade_value || assignmentTaskState?.assignmentTask?.max_grade_value || 100,
      assignmentTaskUUID,
      assignmentUUID: assignment.assignment_object.assignment_uuid,
      accessToken: access_token,
      username: session?.data?.user?.username,
      assignmentTaskSubmissionUUID: userSubmission.assignment_task_submission_uuid,
      taskSubmissionPayload: userSubmission.task_submission,
      onSuccess: () => onGraded?.(),
    })
  }

  const submitted = userSubmission?.task_submission ?? {}
  const pinned: string | undefined = submitted.pinned_commit
  const problem: string | undefined = submitted.repository_problem

  return (
    <AssignmentBoxUI
      type="repository"
      view={view}
      saveFC={saveFC}
      submitFC={submitFC}
      taskUUID={assignmentTaskUUID}
      gradeCustomFC={gradeCustomFC}
      currentPoints={userSubmission?.grade}
      currentFeedback={userSubmission?.task_submission_grade_feedback}
      maxPoints={taskDefinition?.max_grade_value || assignmentTaskState?.assignmentTask?.max_grade_value}
      dirtyValue={link}
      savedValue={savedLink}
    >
      <div className="flex flex-col space-y-4">
        {view === 'teacher' && (
          <div className="flex flex-col space-y-1">
            <label className="text-xs font-semibold text-slate-500">
              {t('assessment.repository.prompt_label', 'What should the repository show?')}
            </label>
            <textarea
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              rows={3}
              placeholder={t('assessment.repository.prompt_placeholder', 'e.g. A personal site with a home page, an about page and a contact form.')}
              className="px-3 py-2 text-sm border border-gray-200 rounded-md bg-white resize-y"
            />
            <p className="text-xs text-slate-500">
              {t('assessment.repository.teacher_hint', 'Learners hand in a link to a public GitHub repository. The code is read, never run, and the commit that was read is kept with the grade.')}
            </p>
          </div>
        )}

        {view === 'student' && (
          <>
            {prompt && <p className={promptTextClass}>{prompt}</p>}
            <input
              type="url"
              inputMode="url"
              value={link}
              onChange={(e) => {
                if (handedIn) return
                interactedRef.current = true
                setLinkError('')
                setLink(e.target.value)
              }}
              readOnly={handedIn}
              placeholder="https://github.com/your-name/your-project"
              aria-label={t('assessment.repository.link_label', 'Link to your GitHub repository')}
              aria-invalid={!!linkError}
              className={answerInputClass}
            />
            {linkError && (
              <p role="alert" className="text-xs font-medium text-rose-600" data-testid="repository-link-error">{linkError}</p>
            )}
            <p className="text-xs text-slate-500">
              {t('assessment.repository.student_hint', 'The repository must be public. Your code is read to be graded and is never run.')}
            </p>
            {handedIn && pinned && (
              <p className="text-xs text-slate-500" data-testid="repository-pinned">
                {t('assessment.repository.pinned', { defaultValue: 'Graded as of commit {{commit}}', commit: pinned.slice(0, 7) })}
              </p>
            )}
          </>
        )}

        {view === 'grading' && (
          <>
            {prompt && <p className="text-sm text-slate-700 whitespace-pre-wrap">{prompt}</p>}
            <div className="flex flex-col space-y-1">
              <label className="text-xs font-semibold text-slate-500">
                {t('assessment.repository.link_label', 'Link to your GitHub repository')}
              </label>
              {savedLink ? (
                <a href={savedLink} target="_blank" rel="noopener noreferrer" className="px-3 py-2 text-sm bg-gray-50 border border-gray-200 rounded-md break-all underline underline-offset-2">
                  {savedLink}
                </a>
              ) : (
                <span className="text-sm italic text-gray-400">{t('assessment.repository.no_link', 'No link handed in')}</span>
              )}
            </div>
            {pinned && (
              <p className="text-xs text-slate-500">
                {t('assessment.repository.pinned_grader', { defaultValue: 'The code that was read is commit {{commit}}.', commit: pinned.slice(0, 7) })}
              </p>
            )}
            {problem && (
              <p className="rounded-md border border-amber-200 bg-amber-50 p-2.5 text-xs font-medium text-amber-800" data-testid="repository-problem">
                {t('assessment.repository.problem', { defaultValue: 'The repository could not be read: {{reason}}', reason: problem })}
              </p>
            )}
          </>
        )}
      </div>
    </AssignmentBoxUI>
  )
}

export default TaskRepositoryObject
