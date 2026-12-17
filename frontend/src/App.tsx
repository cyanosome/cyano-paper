import { useCallback, useEffect, useState } from 'react'
import { KeyRound, Sparkles } from 'lucide-react'
import {
  addReply,
  buildPaperPdf,
  createComment,
  fetchChapterContent,
  fetchPaperDetail,
  ForbiddenError,
  getPdfEmbedUrl,
  initTokenFromUrl,
  listComments,
  runPaperAudit,
  saveChapterContent,
  setStoredToken,
  UnauthorizedError,
  updateCommentStatus,
} from './api/client'
import { ModernReviewLayout } from './components/ModernReviewLayout'
import type {
  AuditFindingOut,
  PaperDetail,
  ReviewComment,
  SelectionDraft,
} from './types/paper'

const REVIEWER_NAME_KEY = 'cyano_reviewer_name'

function parsePaperRoute(pathname: string): { projectId: string; paperId: string } | null {
  const shortMatch = pathname.match(/^\/p\/([^/]+)\/([^/]+)\/?$/)
  if (shortMatch) {
    return {
      projectId: decodeURIComponent(shortMatch[1]),
      paperId: decodeURIComponent(shortMatch[2]),
    }
  }
  const apiStyleMatch = pathname.match(/^\/projects\/([^/]+)\/papers\/([^/]+)\/?$/)
  if (apiStyleMatch) {
    return {
      projectId: decodeURIComponent(apiStyleMatch[1]),
      paperId: decodeURIComponent(apiStyleMatch[2]),
    }
  }
  return null
}

export default function App() {
  const [paper, setPaper] = useState<PaperDetail | null>(null)
  const [activeChapterFile, setActiveChapterFile] = useState<string>('')
  const [chapterContent, setChapterContent] = useState<string>('')
  const [savedContent, setSavedContent] = useState<string>('')
  const [isLoadingChapter, setIsLoadingChapter] = useState<boolean>(false)
  const [isSaving, setIsSaving] = useState<boolean>(false)

  const [comments, setComments] = useState<ReviewComment[]>([])
  const [activeCommentId, setActiveCommentId] = useState<string | null>(null)
  const [auditFindings, setAuditFindings] = useState<AuditFindingOut[]>([])
  const [isReadOnly, setIsReadOnly] = useState<boolean>(true)
  const [reviewerName, setReviewerName] = useState<string>(
    () => localStorage.getItem(REVIEWER_NAME_KEY) || ''
  )

  const [pdfCacheBuster, setPdfCacheBuster] = useState<number>(() => Date.now())
  const [isRebuildingPdf, setIsRebuildingPdf] = useState<boolean>(false)
  const [buildMessage, setBuildMessage] = useState<string | null>(null)
  const [scrollTargetLine, setScrollTargetLine] = useState<number | null>(null)

  const [needsToken, setNeedsToken] = useState<boolean>(false)
  const [tokenInput, setTokenInput] = useState<string>('')
  const [loadError, setLoadError] = useState<string | null>(null)

  const handleSaveReviewerName = useCallback((name: string) => {
    const trimmed = name.trim()
    setReviewerName(trimmed)
    if (trimmed) {
      localStorage.setItem(REVIEWER_NAME_KEY, trimmed)
    }
  }, [])

  const loadChapter = useCallback(
    async (projectId: string, paperId: string, chapterFile: string) => {
      setIsLoadingChapter(true)
      try {
        const res = await fetchChapterContent(projectId, paperId, chapterFile)
        setChapterContent(res.content)
        setSavedContent(res.content)
      } catch (err) {
        if (err instanceof UnauthorizedError) {
          setNeedsToken(true)
        } else {
          setChapterContent('')
          setSavedContent('')
        }
      } finally {
        setIsLoadingChapter(false)
      }
    },
    []
  )

  const loadInitialWorkspace = useCallback(async () => {
    setLoadError(null)
    try {
      initTokenFromUrl()
      const route = parsePaperRoute(window.location.pathname)
      if (!route) {
        setLoadError(
          '論文の専用 URL（例: /p/<project_id>/<paper_id>）からアクセスしてください。'
        )
        return
      }
      setNeedsToken(false)

      const detail = await fetchPaperDetail(route.projectId, route.paperId)
      setPaper(detail)

      const firstExistingChapter =
        detail.chapters.find((c) => c.exists && c.file_name !== '00_abstract.md') ??
        detail.chapters.find((c) => c.exists) ??
        detail.chapters[0]

      const [loadedComments, auditRes] = await Promise.all([
        listComments(detail.project_id, detail.paper_id),
        runPaperAudit(detail.project_id, detail.paper_id).catch(() => null),
      ])

      setComments(loadedComments)
      if (auditRes) {
        setAuditFindings(auditRes.findings)
      }

      if (firstExistingChapter) {
        setActiveChapterFile(firstExistingChapter.file_name)
        await loadChapter(
          detail.project_id,
          detail.paper_id,
          firstExistingChapter.file_name
        )
      }
    } catch (err) {
      if (err instanceof UnauthorizedError) {
        setNeedsToken(true)
      } else if (err instanceof ForbiddenError) {
        setLoadError(
          'この論文へのアクセス権限がありません。許可された Google アカウントでログインしているか確認してください。'
        )
      } else {
        setLoadError(err instanceof Error ? err.message : '初期化に失敗しました。')
      }
    }
  }, [loadChapter])

  useEffect(() => {
    void loadInitialWorkspace()
  }, [loadInitialWorkspace])

  const handleSelectChapter = useCallback(
    (file: string) => {
      if (!paper) return
      setActiveChapterFile(file)
      setActiveCommentId(null)
      void loadChapter(paper.project_id, paper.paper_id, file)
    },
    [paper, loadChapter]
  )

  const handleSaveChapter = useCallback(async () => {
    if (!paper || !activeChapterFile) return
    setIsSaving(true)
    try {
      const res = await saveChapterContent(
        paper.project_id,
        paper.paper_id,
        activeChapterFile,
        chapterContent,
        true
      )
      setSavedContent(chapterContent)
      if (res.audit) {
        setAuditFindings(res.audit.findings)
      }
    } finally {
      setIsSaving(false)
    }
  }, [paper, activeChapterFile, chapterContent])

  const handleSelectComment = useCallback(
    (comment: ReviewComment) => {
      if (!paper) return
      setActiveCommentId(comment.id)
      setScrollTargetLine(comment.line_start)
      if (comment.chapter_file !== activeChapterFile) {
        setActiveChapterFile(comment.chapter_file)
        void loadChapter(paper.project_id, paper.paper_id, comment.chapter_file)
      }
    },
    [paper, activeChapterFile, loadChapter]
  )

  const handleAddComment = useCallback(
    async (draft: SelectionDraft, body: string, authorName: string) => {
      if (!paper) return
      const created = await createComment(paper.project_id, paper.paper_id, {
        chapter_file: draft.chapter_file,
        line_start: draft.line_start,
        line_end: draft.line_end,
        selected_text: draft.selected_text,
        author_name: authorName,
        body,
      })
      setComments((prev) => [created, ...prev])
      setActiveCommentId(created.id)
    },
    [paper]
  )

  const handleToggleResolve = useCallback(
    async (commentId: string) => {
      if (!paper) return
      const target = comments.find((c) => c.id === commentId)
      if (!target) return
      const nextStatus = target.status === 'open' ? 'resolved' : 'open'
      const updated = await updateCommentStatus(
        paper.project_id,
        paper.paper_id,
        commentId,
        nextStatus
      )
      setComments((prev) => prev.map((c) => (c.id === commentId ? updated : c)))
    },
    [paper, comments]
  )

  const handleAddReply = useCallback(
    async (commentId: string, body: string, authorName: string) => {
      if (!paper) return
      const reply = await addReply(paper.project_id, paper.paper_id, commentId, {
        author_name: authorName,
        body,
      })
      setComments((prev) =>
        prev.map((c) =>
          c.id === commentId ? { ...c, replies: [...c.replies, reply] } : c
        )
      )
    },
    [paper]
  )

  const handleRebuildPdf = useCallback(async () => {
    if (!paper) return
    setIsRebuildingPdf(true)
    setBuildMessage(null)
    try {
      const res = await buildPaperPdf(paper.project_id, paper.paper_id)
      setPaper((prev) => (prev ? { ...prev, pdf_available: res.pdf_available } : prev))
      setPdfCacheBuster(Date.now())
      setBuildMessage(
        res.success
          ? `ビルド完了 (${res.size_kb.toFixed(1)} KB)`
          : `ビルド失敗: ${res.message}`
      )
    } catch (err) {
      setBuildMessage(err instanceof Error ? err.message : 'ビルドエラー')
    } finally {
      setIsRebuildingPdf(false)
    }
  }, [paper])

  const handleClearScrollTarget = useCallback(() => {
    setScrollTargetLine(null)
  }, [])

  const handleTokenSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (!tokenInput.trim()) return
    setStoredToken(tokenInput.trim())
    void loadInitialWorkspace()
  }

  if (needsToken) {
    return (
      <div className="flex h-screen w-screen items-center justify-center bg-slate-50 p-4">
        <form
          onSubmit={handleTokenSubmit}
          className="w-full max-w-sm rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
        >
          <div className="mb-3 flex items-center gap-2 text-slate-800">
            <KeyRound className="h-5 w-5 text-blue-600" />
            <h1 className="text-base font-semibold">レビューアクセストークン</h1>
          </div>
          <p className="mb-4 text-xs text-slate-500">
            共有されたアクセスパスコードまたはトークンを入力してください。
          </p>
          <input
            type="password"
            value={tokenInput}
            onChange={(e) => setTokenInput(e.target.value)}
            placeholder="トークンを入力..."
            className="mb-3 w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none"
            autoFocus
          />
          <button
            type="submit"
            className="w-full rounded-lg bg-blue-600 py-2 text-sm font-medium text-white hover:bg-blue-700"
          >
            レビュー画面を開く
          </button>
        </form>
      </div>
    )
  }

  if (loadError) {
    return (
      <div className="flex h-screen w-screen flex-col items-center justify-center gap-3 bg-slate-50 p-6 text-center">
        <p className="text-sm font-medium text-rose-600">{loadError}</p>
        <button
          type="button"
          onClick={() => void loadInitialWorkspace()}
          className="rounded-md bg-blue-600 px-4 py-1.5 text-xs font-medium text-white hover:bg-blue-700"
        >
          再読み込み
        </button>
      </div>
    )
  }

  if (!paper) {
    return (
      <div className="flex h-screen w-screen items-center justify-center bg-slate-50 text-xs text-slate-500">
        論文ワークスペースを読み込み中...
      </div>
    )
  }

  const pdfUrl = paper.pdf_available
    ? getPdfEmbedUrl(paper.project_id, paper.paper_id, pdfCacheBuster)
    : null

  return (
    <div className="flex h-screen w-screen flex-col overflow-hidden bg-slate-100">
      {/* Clean Production Header (no competition switcher, no right-side reviewer name input) */}
      <header className="flex shrink-0 items-center justify-between gap-3 border-b border-slate-200 bg-white px-4 py-2 text-slate-800">
        <div className="flex min-w-0 items-center gap-2.5">
          <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-blue-600 text-white shadow-xs">
            <Sparkles className="h-4 w-4" />
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <span className="truncate text-sm font-semibold text-slate-900">
                {paper.title}
              </span>
              <span className="shrink-0 whitespace-nowrap rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] text-slate-600">
                {paper.project_id}/{paper.paper_id}
              </span>
            </div>
          </div>
        </div>

        <div className="flex shrink-0 items-center gap-2 text-xs text-slate-500">
          <span className="whitespace-nowrap rounded-md bg-slate-100 px-2 py-1 font-mono text-[11px] text-slate-600">
            {paper.society} • {paper.writing_phase}
          </span>
        </div>
      </header>

      <main className="flex-1 overflow-hidden">
        <ModernReviewLayout
          paper={paper}
          activeChapterFile={activeChapterFile}
          chapterContent={chapterContent}
          isDirty={chapterContent !== savedContent}
          isSaving={isSaving}
          isLoadingChapter={isLoadingChapter}
          onSelectChapter={handleSelectChapter}
          onChangeContent={setChapterContent}
          onSaveChapter={handleSaveChapter}
          comments={comments}
          activeCommentId={activeCommentId}
          onSelectComment={handleSelectComment}
          onAddComment={handleAddComment}
          onToggleResolve={handleToggleResolve}
          onAddReply={handleAddReply}
          auditFindings={auditFindings}
          isReadOnly={isReadOnly}
          onToggleReadOnly={setIsReadOnly}
          reviewerName={reviewerName}
          onSaveReviewerName={handleSaveReviewerName}
          pdfUrl={pdfUrl}
          isRebuildingPdf={isRebuildingPdf}
          buildMessage={buildMessage}
          onRebuildPdf={handleRebuildPdf}
          scrollTargetLine={scrollTargetLine}
          onClearScrollTarget={handleClearScrollTarget}
        />
      </main>
    </div>
  )
}
