import { useState } from 'react'
import { CheckCircle2, CircleDot, MessageSquare, Reply, Send } from 'lucide-react'
import type { ReviewComment } from '../types/paper'

interface CommentThreadCardProps {
  comment: ReviewComment
  isActive: boolean
  reviewerName: string
  onSaveReviewerName: (name: string) => void
  onSelect: () => void
  onToggleResolve: () => void
  onAddReply: (body: string, authorName: string) => Promise<void>
}

export function CommentThreadCard({
  comment,
  isActive,
  reviewerName,
  onSaveReviewerName,
  onSelect,
  onToggleResolve,
  onAddReply,
}: CommentThreadCardProps) {
  const [replyOpen, setReplyOpen] = useState(false)
  const [replyText, setReplyText] = useState('')
  const [nameInput, setNameInput] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const isResolved = comment.status === 'resolved'
  const effectiveName = (reviewerName || nameInput).trim()

  const handleReplySubmit = async () => {
    if (!replyText.trim() || !effectiveName) return
    setSubmitting(true)
    try {
      if (!reviewerName) {
        onSaveReviewerName(effectiveName)
      }
      await onAddReply(replyText.trim(), effectiveName)
      setReplyText('')
      setReplyOpen(false)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div
      onClick={onSelect}
      className={`cursor-pointer rounded-lg border p-2.5 transition ${
        isActive
          ? 'border-blue-400 bg-blue-50/40 ring-1 ring-blue-200'
          : 'border-slate-200 bg-white hover:border-slate-300'
      } ${isResolved ? 'opacity-65' : ''}`}
    >
      {/* Header */}
      <div className="mb-1.5 flex items-center justify-between gap-2">
        <div className="flex min-w-0 items-center gap-1.5">
          <span className="truncate text-xs font-semibold text-slate-800">
            {comment.author_name}
          </span>
          <span className="shrink-0 whitespace-nowrap rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] text-slate-600">
            L{comment.line_start}
            {comment.line_end !== comment.line_start ? `-${comment.line_end}` : ''}
          </span>
        </div>

        <button
          type="button"
          onClick={(e) => {
            e.stopPropagation()
            onToggleResolve()
          }}
          className={`inline-flex shrink-0 items-center gap-1 whitespace-nowrap rounded-full px-2 py-0.5 text-[10px] font-medium transition ${
            isResolved
              ? 'bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200'
              : 'bg-amber-50 text-amber-700 ring-1 ring-amber-200 hover:bg-emerald-50 hover:text-emerald-700'
          }`}
          title={isResolved ? '未解決に戻す' : '解決済みにする'}
        >
          {isResolved ? (
            <>
              <CheckCircle2 className="h-3 w-3" />
              Resolved
            </>
          ) : (
            <>
              <CircleDot className="h-3 w-3" />
              Open
            </>
          )}
        </button>
      </div>

      {/* Quoted text */}
      {comment.selected_text && (
        <div className="mb-1.5 border-l-2 border-amber-400 pl-2 text-[11px] italic text-slate-500 line-clamp-2">
          “{comment.selected_text}”
        </div>
      )}

      {/* Body */}
      <p className="text-xs leading-relaxed text-slate-700">{comment.body}</p>

      {/* Replies */}
      {comment.replies.length > 0 && (
        <div className="mt-2 space-y-1.5 border-t border-slate-100 pt-2">
          {comment.replies.map((r) => (
            <div key={r.id} className="rounded bg-slate-50 p-1.5 text-[11px] text-slate-700">
              <div className="mb-0.5 flex items-center justify-between gap-2">
                <span className="font-semibold">{r.author_name}</span>
                <span className="shrink-0 text-[10px] opacity-60">
                  {r.created_at.slice(0, 16).replace('T', ' ')}
                </span>
              </div>
              <p className="leading-snug">{r.body}</p>
            </div>
          ))}
        </div>
      )}

      {/* Footer */}
      <div className="mt-2 flex items-center justify-between text-[10px]">
        <span className="text-slate-400">
          {comment.created_at.slice(0, 16).replace('T', ' ')}
        </span>
        <button
          type="button"
          onClick={(e) => {
            e.stopPropagation()
            setReplyOpen((v) => !v)
          }}
          className="inline-flex items-center gap-1 rounded px-1.5 py-0.5 font-medium text-blue-600 hover:bg-blue-50"
        >
          <Reply className="h-3 w-3" />
          返信 ({comment.replies.length})
        </button>
      </div>

      {replyOpen && (
        <div onClick={(e) => e.stopPropagation()} className="mt-2 space-y-1.5">
          {!reviewerName && (
            <input
              type="text"
              value={nameInput}
              onChange={(e) => setNameInput(e.target.value)}
              placeholder="お名前（初回のみ入力）"
              className="w-full rounded border border-slate-200 bg-white px-2 py-1 text-xs text-slate-800 focus:border-blue-500 focus:outline-none"
            />
          )}
          <div className="flex items-center gap-1.5">
            <input
              type="text"
              value={replyText}
              onChange={(e) => setReplyText(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') void handleReplySubmit()
              }}
              placeholder="返信を入力..."
              className="flex-1 rounded border border-slate-200 bg-white px-2 py-1 text-xs text-slate-800 focus:border-blue-500 focus:outline-none"
            />
            <button
              type="button"
              onClick={() => void handleReplySubmit()}
              disabled={!replyText.trim() || !effectiveName || submitting}
              className="rounded bg-blue-600 p-1.5 text-white hover:bg-blue-700 disabled:opacity-50"
              title="送信"
            >
              <Send className="h-3 w-3" />
            </button>
          </div>
        </div>
      )}
    </div>
  )
}

export function CommentEmptyState() {
  return (
    <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-slate-200 p-5 text-center text-xs text-slate-400">
      <MessageSquare className="mb-1.5 h-5 w-5 opacity-60" />
      まだコメントがありません。
      <br />
      本文を選択してコメントを追加できます。
    </div>
  )
}
