import { useState } from 'react'
import { Panel, PanelGroup, PanelResizeHandle } from 'react-resizable-panels'
import {
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  Eye,
  FileCheck2,
  Info,
  MessageSquare,
  Pencil,
  Save,
} from 'lucide-react'
import type {
  AuditFindingOut,
  ChapterInfo,
  PaperDetail,
  ReviewComment,
  SelectionDraft,
} from '../types/paper'
import { SharedCodeMirrorPane } from './SharedCodeMirrorPane'
import { PdfPreviewPane } from './PdfPreviewPane'
import { CommentEmptyState, CommentThreadCard } from './CommentThreadCard'

type LeftTab = 'review' | 'chapters' | 'audit'

interface ModernReviewLayoutProps {
  paper: PaperDetail
  activeChapterFile: string
  chapterContent: string
  isDirty: boolean
  isSaving: boolean
  isLoadingChapter: boolean
  onSelectChapter: (file: string) => void
  onChangeContent: (content: string) => void
  onSaveChapter: () => Promise<void>
  comments: ReviewComment[]
  activeCommentId: string | null
  onSelectComment: (comment: ReviewComment) => void
  onAddComment: (draft: SelectionDraft, body: string, authorName: string) => Promise<void>
  onToggleResolve: (commentId: string) => Promise<void>
  onAddReply: (commentId: string, body: string, authorName: string) => Promise<void>
  auditFindings: AuditFindingOut[]
  isReadOnly: boolean
  onToggleReadOnly: (readOnly: boolean) => void
  reviewerName: string
  onSaveReviewerName: (name: string) => void
  pdfUrl: string | null
  isRebuildingPdf: boolean
  buildMessage: string | null
  onRebuildPdf: () => Promise<void>
  scrollTargetLine: number | null
  onClearScrollTarget: () => void
}

export function ModernReviewLayout({
  paper,
  activeChapterFile,
  chapterContent,
  isDirty,
  isSaving,
  isLoadingChapter,
  onSelectChapter,
  onChangeContent,
  onSaveChapter,
  comments,
  activeCommentId,
  onSelectComment,
  onAddComment,
  onToggleResolve,
  onAddReply,
  auditFindings,
  isReadOnly,
  onToggleReadOnly,
  reviewerName,
  onSaveReviewerName,
  pdfUrl,
  isRebuildingPdf,
  buildMessage,
  onRebuildPdf,
  scrollTargetLine,
  onClearScrollTarget,
}: ModernReviewLayoutProps) {
  const [leftTab, setLeftTab] = useState<LeftTab>('review')
  const [filterOpenOnly, setFilterOpenOnly] = useState(false)

  const activeChapter: ChapterInfo =
    paper.chapters.find((c) => c.file_name === activeChapterFile) ??
    paper.chapters[0] ?? {
      file_name: activeChapterFile,
      title: activeChapterFile,
      role: 'chapter',
      min_chars: 0,
      max_chars: 0,
      target_page: 1,
      exists: true,
    }

  const visibleComments = comments.filter((c) =>
    filterOpenOnly ? c.status === 'open' : true
  )

  const blockerCount = auditFindings.filter((f) => f.severity === 'BLOCKER').length

  return (
    <PanelGroup direction="horizontal" className="h-full w-full bg-slate-50">
      {/* Left Pane: Tabbed Panel (Reviews / Chapters / Audit) without progress bar */}
      <Panel defaultSize={25} minSize={18} maxSize={38}>
        <div className="flex h-full flex-col border-r border-slate-200 bg-white">
          <div className="grid grid-cols-3 border-b border-slate-200 bg-slate-50/70 p-1 text-xs">
            <button
              type="button"
              onClick={() => setLeftTab('review')}
              className={`flex items-center justify-center gap-1 whitespace-nowrap rounded-md py-1.5 font-medium transition ${
                leftTab === 'review'
                  ? 'bg-white text-blue-700 shadow-xs ring-1 ring-slate-200/80'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <MessageSquare className="h-3.5 w-3.5 shrink-0" />
              レビュー
            </button>
            <button
              type="button"
              onClick={() => setLeftTab('chapters')}
              className={`flex items-center justify-center gap-1 whitespace-nowrap rounded-md py-1.5 font-medium transition ${
                leftTab === 'chapters'
                  ? 'bg-white text-blue-700 shadow-xs ring-1 ring-slate-200/80'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <BookOpen className="h-3.5 w-3.5 shrink-0" />
              章一覧
            </button>
            <button
              type="button"
              onClick={() => setLeftTab('audit')}
              className={`flex items-center justify-center gap-1 whitespace-nowrap rounded-md py-1.5 font-medium transition ${
                leftTab === 'audit'
                  ? 'bg-white text-blue-700 shadow-xs ring-1 ring-slate-200/80'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <FileCheck2 className="h-3.5 w-3.5 shrink-0" />
              監査 ({auditFindings.length})
            </button>
          </div>

          <div className="flex-1 overflow-y-auto p-3">
            {leftTab === 'review' && (
              <div className="space-y-2.5">
                <div className="flex items-center justify-between">
                  <span className="text-[11px] font-medium text-slate-500">
                    全章コメント ({visibleComments.length})
                  </span>
                  <label className="flex cursor-pointer items-center gap-1.5 text-[11px] text-slate-600">
                    <input
                      type="checkbox"
                      checked={filterOpenOnly}
                      onChange={(e) => setFilterOpenOnly(e.target.checked)}
                      className="rounded border-slate-300 text-blue-600"
                    />
                    未解決のみ
                  </label>
                </div>

                {visibleComments.length === 0 ? (
                  <CommentEmptyState />
                ) : (
                  visibleComments.map((c) => (
                    <div key={c.id} className="space-y-1">
                      <div className="flex items-center justify-between px-0.5 text-[10px] font-medium text-slate-400">
                        <span>{c.chapter_file}</span>
                      </div>
                      <CommentThreadCard
                        comment={c}
                        isActive={c.id === activeCommentId}
                        reviewerName={reviewerName}
                        onSaveReviewerName={onSaveReviewerName}
                        onSelect={() => onSelectComment(c)}
                        onToggleResolve={() => void onToggleResolve(c.id)}
                        onAddReply={(body, author) => onAddReply(c.id, body, author)}
                      />
                    </div>
                  ))
                )}
              </div>
            )}

            {leftTab === 'chapters' && (
              <div className="space-y-2">
                {paper.chapters.map((ch) => {
                  const isSelected = ch.file_name === activeChapterFile
                  const openCount = comments.filter(
                    (c) => c.chapter_file === ch.file_name && c.status === 'open'
                  ).length
                  return (
                    <button
                      key={ch.file_name}
                      type="button"
                      onClick={() => onSelectChapter(ch.file_name)}
                      className={`w-full rounded-xl border p-3 text-left transition ${
                        isSelected
                          ? 'border-blue-300 bg-blue-50/50 ring-1 ring-blue-200'
                          : 'border-slate-200 bg-white hover:border-slate-300'
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="truncate text-xs font-semibold text-slate-800">
                          {ch.title}
                        </span>
                        {openCount > 0 && (
                          <span className="shrink-0 whitespace-nowrap rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-semibold text-amber-800">
                            {openCount} Open
                          </span>
                        )}
                      </div>
                      <div className="mt-1 flex items-center justify-between text-[11px] text-slate-500">
                        <span className="font-mono">{ch.file_name}</span>
                        <span className="whitespace-nowrap">目標 {ch.target_page}p</span>
                      </div>
                    </button>
                  )
                })}
              </div>
            )}

            {leftTab === 'audit' && (
              <div className="space-y-2">
                <div
                  className={`rounded-lg p-2.5 text-xs ring-1 ${
                    blockerCount === 0
                      ? 'bg-emerald-50 text-emerald-800 ring-emerald-200'
                      : 'bg-rose-50 text-rose-800 ring-rose-200'
                  }`}
                >
                  <div className="flex items-center gap-1.5 font-semibold">
                    {blockerCount === 0 ? (
                      <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                    ) : (
                      <AlertTriangle className="h-4 w-4 text-rose-600" />
                    )}
                    BLOCKER 欠陥 {blockerCount} 件
                  </div>
                </div>
                {auditFindings.map((f, idx) => (
                  <div
                    key={idx}
                    className="rounded-lg border border-slate-200 bg-slate-50/60 p-2.5 text-xs"
                  >
                    <div className="mb-1 flex items-center justify-between gap-2">
                      <span
                        className={`inline-flex shrink-0 items-center gap-1 rounded px-1.5 py-0.5 text-[10px] font-semibold ${
                          f.severity === 'BLOCKER'
                            ? 'bg-rose-100 text-rose-800'
                            : f.severity === 'MAJOR' || f.severity === 'MINOR'
                              ? 'bg-amber-100 text-amber-800'
                              : 'bg-sky-100 text-sky-800'
                        }`}
                      >
                        {f.severity === 'INFO' ? (
                          <Info className="h-3 w-3" />
                        ) : (
                          <AlertTriangle className="h-3 w-3" />
                        )}
                        {f.severity}
                      </span>
                      <span className="truncate font-mono text-[10px] text-slate-400">
                        {f.file}
                        {f.line ? `:L${f.line}` : ''}
                      </span>
                    </div>
                    <p className="text-[11.5px] text-slate-700">{f.message}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </Panel>

      <PanelResizeHandle className="w-1 bg-slate-200 transition-colors hover:bg-blue-500" />

      {/* Center Pane: Editor (no helper annotation line) */}
      <Panel defaultSize={39} minSize={25}>
        <div className="flex h-full flex-col bg-white">
          <div className="flex items-center justify-between gap-2 border-b border-slate-200 px-4 py-2">
            <h2 className="truncate text-sm font-semibold text-slate-800">
              {activeChapter.title}
            </h2>

            <div className="flex shrink-0 items-center gap-2">
              {!isReadOnly && (
                <button
                  type="button"
                  onClick={() => void onSaveChapter()}
                  disabled={!isDirty || isSaving}
                  className="inline-flex items-center gap-1 whitespace-nowrap rounded-md bg-blue-600 px-2.5 py-1 text-xs font-medium text-white shadow-xs transition hover:bg-blue-700 disabled:opacity-40"
                >
                  <Save className="h-3.5 w-3.5" />
                  {isSaving ? '保存中...' : isDirty ? '保存して監査' : '保存済み'}
                </button>
              )}

              <div className="inline-flex rounded-full bg-slate-100 p-0.5 text-xs">
                <button
                  type="button"
                  onClick={() => onToggleReadOnly(true)}
                  className={`inline-flex items-center gap-1 whitespace-nowrap rounded-full px-3 py-1 font-medium transition ${
                    isReadOnly
                      ? 'bg-white text-blue-700 shadow-xs'
                      : 'text-slate-500 hover:text-slate-800'
                  }`}
                >
                  <Eye className="h-3.5 w-3.5" />
                  査読モード
                </button>
                <button
                  type="button"
                  onClick={() => onToggleReadOnly(false)}
                  className={`inline-flex items-center gap-1 whitespace-nowrap rounded-full px-3 py-1 font-medium transition ${
                    !isReadOnly
                      ? 'bg-white text-emerald-700 shadow-xs'
                      : 'text-slate-500 hover:text-slate-800'
                  }`}
                >
                  <Pencil className="h-3.5 w-3.5" />
                  著者編集
                </button>
              </div>
            </div>
          </div>

          <div className="flex-1 overflow-hidden">
            {isLoadingChapter ? (
              <div className="flex h-full items-center justify-center text-xs text-slate-400">
                読み込み中...
              </div>
            ) : (
              <SharedCodeMirrorPane
                chapterFile={activeChapter.file_name}
                content={chapterContent}
                isReadOnly={isReadOnly}
                reviewerName={reviewerName}
                onSaveReviewerName={onSaveReviewerName}
                comments={comments}
                activeCommentId={activeCommentId}
                scrollTargetLine={scrollTargetLine}
                onClearScrollTarget={onClearScrollTarget}
                onChangeContent={onChangeContent}
                onAddComment={onAddComment}
              />
            )}
          </div>
        </div>
      </Panel>

      <PanelResizeHandle className="w-1 bg-slate-200 transition-colors hover:bg-blue-500" />

      {/* Right Pane: PDF Preview */}
      <Panel defaultSize={36} minSize={24}>
        <PdfPreviewPane
          paperTitle={paper.title}
          society={paper.society}
          maxPages={paper.max_pages}
          pdfAvailable={paper.pdf_available}
          pdfUrl={pdfUrl}
          isRebuilding={isRebuildingPdf}
          buildMessage={buildMessage}
          onRebuild={() => void onRebuildPdf()}
        />
      </Panel>
    </PanelGroup>
  )
}
