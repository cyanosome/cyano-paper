export interface PaperRef {
  project_id: string
  paper_id: string
  title: string
  society: string
  writing_phase: string
}

export interface ProjectSummary {
  project_id: string
  name: string
  papers: PaperRef[]
}

export interface ChapterInfo {
  file_name: string
  title: string
  role: string
  min_chars: number
  max_chars: number
  target_page: number
  exists: boolean
}

export interface PaperDetail {
  project_id: string
  paper_id: string
  title: string
  society: string
  writing_phase: string
  citation_mode: string
  max_pages: number
  pdf_available: boolean
  chapters: ChapterInfo[]
}

export interface ChapterContentResponse {
  project_id: string
  paper_id: string
  chapter_file: string
  content: string
  line_count: number
}

export interface AuditFindingOut {
  severity: string
  category: string
  file: string
  line: number | null
  message: string
  snippet: string
}

export interface AuditResponse {
  summary: Record<string, unknown>
  chapters: Array<Record<string, unknown>>
  findings: AuditFindingOut[]
}

export interface ChapterUpdateResponse {
  saved: boolean
  chapter_file: string
  audit: AuditResponse | null
}

export interface BuildResponse {
  success: boolean
  pdf_available: boolean
  message: string
  size_kb: number
}

export interface ReplyOut {
  id: string
  comment_id: string
  author_name: string
  body: string
  created_at: string
}

export interface ReviewComment {
  id: string
  project_id: string
  paper_id: string
  chapter_file: string
  line_start: number
  line_end: number
  selected_text: string
  author_name: string
  body: string
  status: 'open' | 'resolved'
  created_at: string
  updated_at: string
  replies: ReplyOut[]
}

export interface SelectionDraft {
  chapter_file: string
  line_start: number
  line_end: number
  selected_text: string
}
