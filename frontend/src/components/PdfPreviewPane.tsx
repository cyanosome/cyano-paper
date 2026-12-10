import { FileText, RefreshCw } from 'lucide-react'

interface PdfPreviewPaneProps {
  paperTitle: string
  society: string
  maxPages: number
  pdfAvailable: boolean
  pdfUrl: string | null
  isRebuilding: boolean
  buildMessage: string | null
  onRebuild: () => void
}

export function PdfPreviewPane({
  society,
  maxPages,
  pdfAvailable,
  pdfUrl,
  isRebuilding,
  buildMessage,
  onRebuild,
}: PdfPreviewPaneProps) {
  return (
    <div className="flex h-full flex-col bg-slate-100">
      {/* Toolbar: strictly nowrap controls so nothing wraps or clips */}
      <div className="flex flex-nowrap items-center justify-between gap-2 border-b border-slate-200 bg-white px-3 py-2 text-xs text-slate-700">
        <div className="flex min-w-0 items-center gap-2">
          <FileText className="h-4 w-4 shrink-0 text-rose-500" />
          <span className="truncate font-semibold">
            {society.toUpperCase()} PDF プレビュー
          </span>
        </div>

        <div className="flex shrink-0 items-center gap-2">
          <span className="whitespace-nowrap rounded border border-slate-200 bg-slate-50 px-2 py-0.5 font-mono text-[11px] text-slate-600">
            上限 {maxPages} Pages
          </span>
          <button
            type="button"
            onClick={onRebuild}
            disabled={isRebuilding}
            className="inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-md bg-blue-600 px-2.5 py-1 text-xs font-medium text-white shadow-xs transition hover:bg-blue-700 disabled:opacity-60"
          >
            <RefreshCw className={`h-3.5 w-3.5 shrink-0 ${isRebuilding ? 'animate-spin' : ''}`} />
            {isRebuilding ? 'ビルド中...' : 'PDF 再ビルド'}
          </button>
        </div>
      </div>

      {buildMessage && (
        <div className="border-b border-slate-200 bg-slate-50 px-3 py-1.5 text-[11px] text-slate-600">
          {buildMessage}
        </div>
      )}

      {/* PDF Body */}
      <div className="flex-1 overflow-hidden">
        {pdfAvailable && pdfUrl ? (
          <iframe
            title="Compiled Paper PDF"
            src={pdfUrl}
            className="h-full w-full border-0 bg-slate-200"
          />
        ) : (
          <div className="flex h-full flex-col items-center justify-center p-6 text-center text-slate-500">
            <FileText className="mb-3 h-10 w-10 text-slate-300" />
            <p className="text-sm font-medium text-slate-700">
              コンパイル済み PDF がまだありません
            </p>
            <p className="mt-1 max-w-xs text-xs text-slate-500">
              右上の「PDF 再ビルド」をクリックして LaTeX / Typst コンパイルを実行してください。
            </p>
            <button
              type="button"
              onClick={onRebuild}
              disabled={isRebuilding}
              className="mt-4 inline-flex items-center gap-1.5 whitespace-nowrap rounded-md bg-blue-600 px-3.5 py-1.5 text-xs font-medium text-white shadow-xs hover:bg-blue-700 disabled:opacity-60"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${isRebuilding ? 'animate-spin' : ''}`} />
              {isRebuilding ? 'ビルド中...' : 'PDF をビルドする'}
            </button>
          </div>
        )}
      </div>
    </div>
  )
}
