import React, { useEffect, useState } from 'react'
import { Download, FileText, Search, Sparkles, Trash2, UploadCloud } from 'lucide-react'
import { api, triggerTextDownload } from '../services/api'
import MarkdownView from '../components/MarkdownView'

export default function DocumentsPage({ user }) {
  const [docs, setDocs] = useState([])
  const [subjects, setSubjects] = useState([])
  const [selected, setSelected] = useState(null)
  const [subjectId, setSubjectId] = useState('')
  const [uploading, setUploading] = useState(false)
  const [question, setQuestion] = useState('')
  const [qaResult, setQaResult] = useState(null)
  const [asking, setAsking] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')

  const load = async () => {
    try {
      const [d, s] = await Promise.all([api.documents(), api.subjects()])
      setDocs(d)
      setSubjects(s)
      if (d.length > 0 && !selected) setSelected(d[0])
    } catch (e) {
      setError(e.message)
    }
  }

  useEffect(() => {
    load()
  }, [])

  const handleUpload = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    setError('')
    setMessage('')
    setUploading(true)
    try {
      const fd = new FormData()
      fd.append('file', file)
      if (subjectId) fd.append('subject_id', subjectId)
      fd.append('provider', user?.preferred_provider || 'demo')
      const doc = await api.uploadDocument(fd)
      setDocs((prev) => [doc, ...prev])
      setSelected(doc)
      setQaResult(null)
      setMessage(`Uploaded and indexed "${doc.original_filename}" (${doc.page_count} pages, ${doc.chunk_count} RAG chunks).`)
    } catch (err) {
      setError(err.message)
    } finally {
      setUploading(false)
      e.target.value = ''
    }
  }

  const handleSummarize = async () => {
    if (!selected) return
    setError('')
    setMessage('')
    try {
      const res = await api.summarizeDocument(selected.id, user?.preferred_provider || 'demo')
      setSelected({ ...selected, summary: res.summary })
      setDocs((prev) => prev.map((d) => (d.id === selected.id ? { ...d, summary: res.summary } : d)))
      setMessage('Summary regenerated and saved to Notes.')
    } catch (err) {
      setError(err.message)
    }
  }

  const handleAsk = async (e) => {
    e.preventDefault()
    if (!selected || !question.trim()) return
    setError('')
    setAsking(true)
    try {
      const res = await api.askDocument(selected.id, {
        question: question.trim(),
        provider: user?.preferred_provider || 'demo',
      })
      setQaResult(res)
    } catch (err) {
      setError(err.message)
    } finally {
      setAsking(false)
    }
  }

  const handleDownload = async () => {
    if (!selected) return
    try {
      const text = await api.downloadDocumentNotes(selected.id)
      triggerTextDownload(text, `${selected.original_filename}_notes.md`)
    } catch (err) {
      setError(err.message)
    }
  }

  const handleDelete = async (id) => {
    await api.deleteDocument(id)
    setDocs((prev) => prev.filter((d) => d.id !== id))
    if (selected?.id === id) setSelected(null)
  }

  return (
    <div className="space-y-6">
      {/* Upload Card */}
      <div className="glass-card p-5 flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
        <div>
          <h2 className="text-base font-bold text-white">PDF &amp; Notes Analyzer (RAG)</h2>
          <p className="text-xs text-slate-400 mt-0.5">
            Upload PDF, TXT, or MD study materials (max 20 MB). Pages are chunked, embedded, and indexed for page-cited Q&amp;A.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <select className="input-field py-2 text-xs w-44" value={subjectId} onChange={(e) => setSubjectId(e.target.value)}>
            <option value="">Tag Subject (Optional)</option>
            {subjects.map((s) => (
              <option key={s.id} value={s.id}>{s.name}</option>
            ))}
          </select>
          <label className="btn-primary cursor-pointer">
            <UploadCloud className="h-4 w-4" />
            {uploading ? 'Indexing...' : 'Upload PDF / Notes'}
            <input type="file" accept=".pdf,.txt,.md" className="hidden" onChange={handleUpload} disabled={uploading} />
          </label>
        </div>
      </div>

      {error && <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-2.5 text-xs text-rose-300">{error}</div>}
      {message && <div className="rounded-xl border border-emerald-500/40 bg-emerald-500/10 px-4 py-2.5 text-xs text-emerald-300">{message}</div>}

      <div className="grid lg:grid-cols-12 gap-6">
        {/* Document List */}
        <div className="lg:col-span-4 glass-card p-4 space-y-2.5">
          <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400 px-1">My Library ({docs.length})</h3>
          {docs.length === 0 ? (
            <div className="text-center py-10 text-xs text-slate-500">
              No study documents yet. Upload your first lecture PDF above.
            </div>
          ) : (
            docs.map((doc) => (
              <div
                key={doc.id}
                onClick={() => {
                  setSelected(doc)
                  setQaResult(null)
                }}
                className={`cursor-pointer rounded-xl border p-3 transition ${
                  selected?.id === doc.id
                    ? 'border-cyan-500/40 bg-cyan-500/10'
                    : 'border-slate-800 bg-slate-950/60 hover:border-slate-700'
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-start gap-2.5 min-w-0">
                    <FileText className="h-4 w-4 text-cyan-400 shrink-0 mt-0.5" />
                    <div className="min-w-0">
                      <p className="truncate text-xs font-semibold text-white">{doc.original_filename}</p>
                      <p className="text-[11px] text-slate-400 mt-0.5">
                        {doc.page_count} pages · {doc.chunk_count} chunks · {doc.status}
                      </p>
                      <p className="text-[10px] text-slate-500 mt-0.5">Index: {doc.embedding_provider}</p>
                    </div>
                  </div>
                  <button
                    onClick={(e) => {
                      e.stopPropagation()
                      handleDelete(doc.id)
                    }}
                    className="text-slate-500 hover:text-rose-400"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            ))
          )}
        </div>

        {/* Document Detail & RAG Q&A */}
        <div className="lg:col-span-8 space-y-5">
          {!selected ? (
            <div className="glass-card p-10 text-center text-sm text-slate-400">
              Select a document from the left to view its summary and ask page-referenced questions.
            </div>
          ) : (
            <>
              <div className="glass-card p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h3 className="text-sm font-bold text-white">{selected.original_filename}</h3>
                    <p className="text-xs text-slate-400">
                      {(selected.file_size_bytes / 1024).toFixed(1)} KB · {selected.page_count} pages · {selected.chunk_count} indexed chunks
                    </p>
                  </div>
                  <div className="flex gap-2">
                    <button onClick={handleSummarize} className="btn-secondary text-xs">
                      <Sparkles className="h-3.5 w-3.5" /> Summarize
                    </button>
                    <button onClick={handleDownload} className="btn-secondary text-xs">
                      <Download className="h-3.5 w-3.5" /> Download Notes
                    </button>
                  </div>
                </div>

                <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-4 max-h-64 overflow-y-auto">
                  <MarkdownView content={selected.summary || 'No summary generated yet. Click Summarize.'} />
                </div>
              </div>

              <div className="glass-card p-5 space-y-4">
                <div>
                  <h3 className="text-sm font-bold text-white">Ask This Document (RAG Q&amp;A)</h3>
                  <p className="text-xs text-slate-400">Retrieves top relevant chunks via cosine similarity with exact page citations.</p>
                </div>
                <form onSubmit={handleAsk} className="flex gap-2.5">
                  <input
                    className="input-field flex-1"
                    placeholder="Ask about a chapter, formula, definition, or concept..."
                    value={question}
                    onChange={(e) => setQuestion(e.target.value)}
                  />
                  <button type="submit" disabled={asking} className="btn-primary">
                    <Search className="h-4 w-4" /> {asking ? 'Searching...' : 'Ask PDF'}
                  </button>
                </form>

                {qaResult && (
                  <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/5 p-4 space-y-3">
                    <div className="flex flex-wrap gap-2 text-[10px] font-semibold">
                      <span className="rounded-full bg-emerald-500/20 px-2.5 py-0.5 text-emerald-300">
                        DOCUMENT-GROUNDED RAG
                      </span>
                      <span className="rounded-full bg-slate-800 px-2.5 py-0.5 text-slate-300 uppercase">
                        {qaResult.provider}
                      </span>
                      {qaResult.is_demo && (
                        <span className="rounded-full bg-amber-500/20 px-2.5 py-0.5 text-amber-300">DEMO MODE</span>
                      )}
                    </div>
                    <MarkdownView content={qaResult.answer} />
                    {qaResult.source_references?.length > 0 && (
                      <div className="pt-2 border-t border-slate-800/80 space-y-1.5">
                        <p className="text-[11px] font-semibold text-cyan-400">Retrieved Page References</p>
                        {qaResult.source_references.map((r, i) => (
                          <div key={i} className="text-[11px] text-slate-300 bg-slate-950/70 border border-slate-800 rounded-lg px-3 py-2">
                            <span className="font-semibold text-white">Page {r.page_number}</span> (Score {Math.round(r.score * 100)}%): {r.snippet}
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  )
}
