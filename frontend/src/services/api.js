const TOKEN_KEY = 'studymate_token'

export function getToken() {
  return localStorage.getItem(TOKEN_KEY) || ''
}

export function setToken(token) {
  if (token) localStorage.setItem(TOKEN_KEY, token)
  else localStorage.removeItem(TOKEN_KEY)
}

async function request(path, options = {}) {
  const token = getToken()
  const headers = { ...(options.headers || {}) }
  if (!(options.body instanceof FormData) && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json'
  }
  if (token) {
    headers['Authorization'] = `Bearer ${token}`
  }

  const res = await fetch(path, { ...options, headers })
  if (res.status === 401 && path !== '/api/auth/login' && path !== '/api/auth/register') {
    setToken('')
  }
  if (!res.ok) {
    let msg = `Request failed (${res.status})`
    try {
      const err = await res.json()
      msg = err.detail || err.message || msg
    } catch {
      // ignore parse failure
    }
    throw new Error(msg)
  }
  const ctype = res.headers.get('content-type') || ''
  if (ctype.includes('application/json')) {
    return res.json()
  }
  return res.text()
}

export const api = {
  // System
  health: () => request('/api/health'),

  // Auth
  register: (body) => request('/api/auth/register', { method: 'POST', body: JSON.stringify(body) }),
  login: (body) => request('/api/auth/login', { method: 'POST', body: JSON.stringify(body) }),
  logout: () => request('/api/auth/logout', { method: 'POST' }),
  me: () => request('/api/auth/me'),
  updateProfile: (body) => request('/api/auth/profile', { method: 'PUT', body: JSON.stringify(body) }),
  providers: () => request('/api/auth/providers'),

  // Chat
  conversations: () => request('/api/chat/conversations'),
  messages: (id) => request(`/api/chat/conversations/${id}/messages`),
  deleteConversation: (id) => request(`/api/chat/conversations/${id}`, { method: 'DELETE' }),
  sendChat: (body) => request('/api/chat/send', { method: 'POST', body: JSON.stringify(body) }),

  // Documents
  documents: () => request('/api/documents'),
  uploadDocument: (formData) => request('/api/documents/upload', { method: 'POST', body: formData }),
  summarizeDocument: (id, provider) =>
    request(`/api/documents/${id}/summarize${provider ? `?provider=${provider}` : ''}`, { method: 'POST' }),
  askDocument: (id, body) => request(`/api/documents/${id}/ask`, { method: 'POST', body: JSON.stringify(body) }),
  explainDocument: (id, body) => request(`/api/documents/${id}/explain`, { method: 'POST', body: JSON.stringify(body) }),
  downloadDocumentNotes: (id) => request(`/api/documents/${id}/download-notes`),
  deleteDocument: (id) => request(`/api/documents/${id}`, { method: 'DELETE' }),

  // Notes
  notes: () => request('/api/notes'),
  generateNote: (body) => request('/api/notes/generate', { method: 'POST', body: JSON.stringify(body) }),
  downloadNote: (id) => request(`/api/notes/${id}/download`),
  deleteNote: (id) => request(`/api/notes/${id}`, { method: 'DELETE' }),

  // Quizzes
  quizzes: () => request('/api/quizzes'),
  generateQuiz: (body) => request('/api/quizzes/generate', { method: 'POST', body: JSON.stringify(body) }),
  submitQuiz: (id, body) => request(`/api/quizzes/${id}/submit`, { method: 'POST', body: JSON.stringify(body) }),
  deleteQuiz: (id) => request(`/api/quizzes/${id}`, { method: 'DELETE' }),

  // Flashcards
  flashcards: (deck) => request(`/api/flashcards${deck ? `?deck_name=${encodeURIComponent(deck)}` : ''}`),
  createFlashcard: (body) => request('/api/flashcards', { method: 'POST', body: JSON.stringify(body) }),
  generateFlashcards: (body) => request('/api/flashcards/generate', { method: 'POST', body: JSON.stringify(body) }),
  reviewFlashcard: (id, difficulty) =>
    request(`/api/flashcards/${id}/review`, { method: 'POST', body: JSON.stringify({ difficulty }) }),
  deleteFlashcard: (id) => request(`/api/flashcards/${id}`, { method: 'DELETE' }),

  // Study Planner
  subjects: () => request('/api/planner/subjects'),
  createSubject: (body) => request('/api/planner/subjects', { method: 'POST', body: JSON.stringify(body) }),
  deleteSubject: (id) => request(`/api/planner/subjects/${id}`, { method: 'DELETE' }),
  plans: () => request('/api/planner/plans'),
  createPlan: (body) => request('/api/planner/plans', { method: 'POST', body: JSON.stringify(body) }),
  updatePlan: (id, body) => request(`/api/planner/plans/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  deletePlan: (id) => request(`/api/planner/plans/${id}`, { method: 'DELETE' }),
  sessions: () => request('/api/planner/sessions'),
  createSession: (body) => request('/api/planner/sessions', { method: 'POST', body: JSON.stringify(body) }),
  updateSession: (id, body) => request(`/api/planner/sessions/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  deleteSession: (id) => request(`/api/planner/sessions/${id}`, { method: 'DELETE' }),
  generateSchedule: (body) =>
    request('/api/planner/generate-revision-schedule', { method: 'POST', body: JSON.stringify(body) }),

  // Analytics
  dashboard: () => request('/api/analytics/dashboard'),
}

export function triggerTextDownload(content, filename) {
  const blob = new Blob([content], { type: 'text/markdown;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  URL.revokeObjectURL(url)
}
