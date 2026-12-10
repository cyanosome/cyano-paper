import { useEffect, useMemo, useRef, useState } from 'react'
import CodeMirror, { ReactCodeMirrorRef } from '@uiw/react-codemirror'
import { markdown } from '@codemirror/lang-markdown'
import { Decoration, DecorationSet, EditorView, ViewUpdate } from '@codemirror/view'
import { RangeSetBuilder } from '@codemirror/state'
import { MessageSquarePlus, Send, User, X } from 'lucide-react'
import type { ReviewComment, SelectionDraft } from '../types/paper'

interface SharedCodeMirrorPaneProps {
  chapterFile: string
  content: string
  isReadOnly: boolean
  reviewerName: string
  onSaveReviewerName: (name: string) => void
  comments: ReviewComment[]
  activeCommentId: string | null
  scrollTargetLine: number | null
  onClearScrollTarget: () => void
  onChangeContent: (nextContent: string) => void
  onAddComment: (draft: SelectionDraft, body: string, authorName: string) => Promise<void>
}

export function SharedCodeMirrorPane({
  chapterFile,
  content,
  isReadOnly,
  reviewerName,
  onSaveReviewerName,
  comments,
  activeCommentId,
  scrollTargetLine,
  onClearScrollTarget,
  onChangeContent,
  onAddComment,
}: SharedCodeMirrorPaneProps) {
  const cmRef = useRef<ReactCodeMirrorRef>(null)
  const [selectionDraft, setSelectionDraft] = useState<SelectionDraft | null>(null)
  const [composerOpen, setComposerOpen] = useState(false)
  const [commentBody, setCommentBody] = useState('')
  const [nameInput, setNameInput] = useState('')
  const [isEditingName, setIsEditingName] = useState(false)
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    setSelectionDraft(null)
    setComposerOpen(false)
    setCommentBody('')
  }, [chapterFile])

  useEffect(() => {
    if (!scrollTargetLine) return
    const view = cmRef.current?.view
    if (!view) return

    const totalLines = view.state.doc.lines
    const clamped = Math.max(1, Math.min(scrollTargetLine, totalLines))
    const lineInfo = view.state.doc.line(clamped)
    view.dispatch({
      effects: EditorView.scrollIntoView(lineInfo.from, { y: 'center' }),
    })
    onClearScrollTarget()
  }, [scrollTargetLine, onClearScrollTarget])

  const commentHighlightExtension = useMemo(() => {
    const chapterComments = comments.filter((c) => c.chapter_file === chapterFile)

    return EditorView.decorations.of((view: EditorView): DecorationSet => {
      const builder = new RangeSetBuilder<Decoration>()
      const lineMap = new Map<number, 'active' | 'comment'>()

      for (const c of chapterComments) {
        const start = Math.max(1, c.line_start)
        const end = Math.min(view.state.doc.lines, Math.max(start, c.line_end))
        for (let ln = start; ln <= end; ln++) {
          const prev = lineMap.get(ln)
          if (c.id === activeCommentId) {
            lineMap.set(ln, 'active')
          } else if (!prev) {
            lineMap.set(ln, 'comment')
          }
        }
      }

      const sortedLines = Array.from(lineMap.keys()).sort((a, b) => a - b)
      for (const ln of sortedLines) {
        if (ln > view.state.doc.lines) continue
        const line = view.state.doc.line(ln)
        const kind = lineMap.get(ln)
        builder.add(
          line.from,
          line.from,
          Decoration.line({
            class: kind === 'active' ? 'cm-line-active-comment' : 'cm-line-has-comment',
          })
        )
      }

      return builder.finish()
    })
  }, [comments, chapterFile, activeCommentId])

  const extensions = useMemo(
    () => [
      markdown(),
      EditorView.lineWrapping,
      EditorView.editable.of(!isReadOnly),
      commentHighlightExtension,
    ],
    [isReadOnly, commentHighlightExtension]
  )

  const handleUpdate = (viewUpdate: ViewUpdate) => {
    if (!viewUpdate.selectionSet) return
    const sel = viewUpdate.state.selection.main
    const doc = viewUpdate.state.doc
    const startLine = doc.lineAt(sel.from)
    const endLine = doc.lineAt(sel.to)

    const rawText = sel.empty
      ? startLine.text.trim()
      : viewUpdate.state.sliceDoc(sel.from, sel.to).trim()

    if (!rawText) {
      if (!composerOpen) setSelectionDraft(null)
      return
    }

    setSelectionDraft({
      chapter_file: chapterFile,
      line_start: startLine.number,
      line_end: endLine.number,
      selected_text: rawText.slice(0, 140),
    })
  }

  const effectiveName = (reviewerName || nameInput).trim()
  const needsNameInput = !reviewerName || isEditingName

  const handleSubmit = async () => {
    if (!selectionDraft || !commentBody.trim() || !effectiveName) return
    setSubmitting(true)
    try {
      if (needsNameInput) {
        onSaveReviewerName(effectiveName)
        setIsEditingName(false)
      }
      await onAddComment(selectionDraft, commentBody.trim(), effectiveName)
      setCommentBody('')
      setComposerOpen(false)
      setSelectionDraft(null)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="relative flex h-full flex-col bg-white">
      {selectionDraft && !composerOpen && (
        <div className="absolute right-4 bottom-4 z-20 flex max-w-[calc(100%-2rem)] items-center gap-2 rounded-full border border-slate-200 bg-white/95 px-3 py-1.5 shadow-lg backdrop-blur">
          <span className="min-w-0 flex-1 truncate text-xs text-slate-500">
            L{selectionDraft.line_start}
            {selectionDraft.line_end !== selectionDraft.line_start
              ? `-L${selectionDraft.line_end}`
              : ''}
            : 「{selectionDraft.selected_text}」
          </span>
          <button
            type="button"
            onClick={() => {
              if (!reviewerName) setNameInput('')
              setComposerOpen(true)
            }}
            className="inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-full bg-blue-600 px-3 py-1 text-xs font-medium text-white transition hover:bg-blue-700"
          >
            <MessageSquarePlus className="h-3.5 w-3.5" />
            コメントを追加
          </button>
        </div>
      )}

      {composerOpen && selectionDraft && (
        <div className="absolute right-5 bottom-4 z-30 w-80 rounded-xl border border-blue-200 bg-white p-3.5 shadow-xl">
          <div className="mb-2 flex items-center justify-between">
            <span className="text-xs font-semibold text-blue-700">
              新規コメント (L{selectionDraft.line_start}
              {selectionDraft.line_end !== selectionDraft.line_start
                ? `-L${selectionDraft.line_end}`
                : ''}
              )
            </span>
            <button
              type="button"
              onClick={() => setComposerOpen(false)}
              className="rounded p-0.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>

          <div className="mb-2 rounded border-l-2 border-amber-400 bg-amber-50/70 px-2 py-1 text-[11px] text-slate-600 line-clamp-2">
            {selectionDraft.selected_text}
          </div>

          {/* First-time reviewer name input (locked & persisted after first submission) */}
          {needsNameInput ? (
            <div className="mb-2">
              <label className="mb-1 block text-[11px] font-medium text-slate-600">
                お名前（初回のみ入力・以降固定）
              </label>
              <input
                type="text"
                value={nameInput}
                onChange={(e) => setNameInput(e.target.value)}
                placeholder="例: 吉田先生"
                className="w-full rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs text-slate-800 focus:border-blue-500 focus:outline-none"
              />
            </div>
          ) : (
            <div className="mb-2 flex items-center justify-between rounded bg-slate-50 px-2 py-1 text-[11px] text-slate-600">
              <span className="flex items-center gap-1">
                <User className="h-3 w-3 text-slate-400" />
                投稿者: <strong className="text-slate-800">{reviewerName}</strong>
              </span>
              <button
                type="button"
                onClick={() => {
                  setNameInput(reviewerName)
                  setIsEditingName(true)
                }}
                className="text-[10px] text-blue-600 hover:underline"
              >
                変更
              </button>
            </div>
          )}

          <textarea
            value={commentBody}
            onChange={(e) => setCommentBody(e.target.value)}
            placeholder="査読コメントや修正提案を入力..."
            rows={3}
            autoFocus={!needsNameInput}
            className="w-full resize-none rounded-lg border border-slate-200 p-2 text-xs text-slate-800 focus:border-blue-500 focus:outline-none"
          />
          <div className="mt-2 flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setComposerOpen(false)}
              className="rounded-md px-2.5 py-1 text-xs text-slate-600 hover:bg-slate-100"
            >
              キャンセル
            </button>
            <button
              type="button"
              onClick={handleSubmit}
              disabled={!commentBody.trim() || !effectiveName || submitting}
              className="inline-flex items-center gap-1 rounded-md bg-blue-600 px-3 py-1 text-xs font-medium text-white hover:bg-blue-700 disabled:opacity-50"
            >
              <Send className="h-3 w-3" />
              {submitting ? '送信中...' : '投稿'}
            </button>
          </div>
        </div>
      )}

      <div className="flex-1 overflow-hidden">
        <CodeMirror
          ref={cmRef}
          value={content}
          height="100%"
          extensions={extensions}
          onChange={(val) => {
            if (!isReadOnly) onChangeContent(val)
          }}
          onUpdate={handleUpdate}
          basicSetup={{
            lineNumbers: true,
            highlightActiveLineGutter: true,
            highlightActiveLine: true,
            foldGutter: false,
          }}
        />
      </div>
    </div>
  )
}
