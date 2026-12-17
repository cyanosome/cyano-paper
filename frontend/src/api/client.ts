import type {
  AuditResponse,
  BuildResponse,
  ChapterContentResponse,
  ChapterUpdateResponse,
  PaperDetail,
  ReplyOut,
  ReviewComment,
} from '../types/paper'

const TOKEN_STORAGE_KEY = 'cyano_review_token'
const API_BASE = '/api'

export class UnauthorizedError extends Error {
  constructor(message = 'Access token is required or invalid.') {
    super(message)
    this.name = 'UnauthorizedError'
  }
}

export class ForbiddenError extends Error {
  constructor(message = 'You do not have permission to access this paper.') {
    super(message)
    this.name = 'ForbiddenError'
  }
}

export function getStoredToken(): string {
  return localStorage.getItem(TOKEN_STORAGE_KEY) || ''
}

export function setStoredToken(token: string): void {
  const trimmed = token.trim()
  if (trimmed) {
    localStorage.setItem(TOKEN_STORAGE_KEY, trimmed)
  } else {
    localStorage.removeItem(TOKEN_STORAGE_KEY)
  }
}

export function initTokenFromUrl(): string {
  const params = new URLSearchParams(window.location.search)
  const urlToken = params.get('token')
  if (urlToken) {
    setStoredToken(urlToken)
    return urlToken.trim()
  }
  return getStoredToken()
}

async function requestJson<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getStoredToken()
  const headers = new Headers(init.headers)
  if (!headers.has('Content-Type') && init.body) {
    headers.set('Content-Type', 'application/json')
  }
  if (token) {
    headers.set('X-Review-Token', token)
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers,
  })

  if (res.status === 401) {
    throw new UnauthorizedError()
  }

  if (res.status === 403) {
    throw new ForbiddenError()
  }

  if (!res.ok) {
    let detail = `HTTP ${res.status}`
    try {
      const data = (await res.json()) as { detail?: string }
      if (data.detail) detail = data.detail
    } catch {
      // ignore non-json error body
    }
    throw new Error(detail)
  }

  return (await res.json()) as T
}

export function fetchPaperDetail(
  projectId: string,
  paperId: string
): Promise<PaperDetail> {
  return requestJson<PaperDetail>(
    `/projects/${encodeURIComponent(projectId)}/papers/${encodeURIComponent(paperId)}`
  )
}

export function fetchChapterContent(
  projectId: string,
  paperId: string,
  chapterFile: string
): Promise<ChapterContentResponse> {
  return requestJson<ChapterContentResponse>(
    `/projects/${encodeURIComponent(projectId)}/papers/${encodeURIComponent(
      paperId
    )}/files/${encodeURIComponent(chapterFile)}`
  )
}

export function saveChapterContent(
  projectId: string,
  paperId: string,
  chapterFile: string,
  content: string,
  runAudit = true
): Promise<ChapterUpdateResponse> {
  return requestJson<ChapterUpdateResponse>(
    `/projects/${encodeURIComponent(projectId)}/papers/${encodeURIComponent(
      paperId
    )}/files/${encodeURIComponent(chapterFile)}`,
    {
      method: 'PUT',
      body: JSON.stringify({ content, run_audit: runAudit }),
    }
  )
}

export function runPaperAudit(
  projectId: string,
  paperId: string
): Promise<AuditResponse> {
  return requestJson<AuditResponse>(
    `/projects/${encodeURIComponent(projectId)}/papers/${encodeURIComponent(
      paperId
    )}/audit`,
    { method: 'POST' }
  )
}

export function buildPaperPdf(
  projectId: string,
  paperId: string
): Promise<BuildResponse> {
  return requestJson<BuildResponse>(
    `/projects/${encodeURIComponent(projectId)}/papers/${encodeURIComponent(
      paperId
    )}/build`,
    { method: 'POST' }
  )
}

export function getPdfEmbedUrl(
  projectId: string,
  paperId: string,
  cacheBuster: number
): string {
  const token = getStoredToken()
  const qs = new URLSearchParams({ t: String(cacheBuster) })
  if (token) {
    qs.set('token', token)
  }
  return `${API_BASE}/projects/${encodeURIComponent(
    projectId
  )}/papers/${encodeURIComponent(paperId)}/pdf?${qs.toString()}`
}

export function listComments(
  projectId: string,
  paperId: string
): Promise<ReviewComment[]> {
  return requestJson<ReviewComment[]>(
    `/projects/${encodeURIComponent(projectId)}/papers/${encodeURIComponent(
      paperId
    )}/comments`
  )
}

export function createComment(
  projectId: string,
  paperId: string,
  payload: {
    chapter_file: string
    line_start: number
    line_end: number
    selected_text: string
    author_name: string
    body: string
  }
): Promise<ReviewComment> {
  return requestJson<ReviewComment>(
    `/projects/${encodeURIComponent(projectId)}/papers/${encodeURIComponent(
      paperId
    )}/comments`,
    {
      method: 'POST',
      body: JSON.stringify(payload),
    }
  )
}

export function updateCommentStatus(
  projectId: string,
  paperId: string,
  commentId: string,
  status: 'open' | 'resolved'
): Promise<ReviewComment> {
  return requestJson<ReviewComment>(
    `/projects/${encodeURIComponent(projectId)}/papers/${encodeURIComponent(
      paperId
    )}/comments/${encodeURIComponent(commentId)}`,
    {
      method: 'PATCH',
      body: JSON.stringify({ status }),
    }
  )
}

export function addReply(
  projectId: string,
  paperId: string,
  commentId: string,
  payload: { author_name: string; body: string }
): Promise<ReplyOut> {
  return requestJson<ReplyOut>(
    `/projects/${encodeURIComponent(projectId)}/papers/${encodeURIComponent(
      paperId
    )}/comments/${encodeURIComponent(commentId)}/replies`,
    {
      method: 'POST',
      body: JSON.stringify(payload),
    }
  )
}
