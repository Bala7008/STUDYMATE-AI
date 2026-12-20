import React, { useEffect, useState } from 'react'
import { BookOpen, Download, Sparkles, Trash2 } from 'lucide-react'
import { api, triggerTextDownload } from '../services/api'
import MarkdownView from '../components/MarkdownView'

const NOTE_TYPES = [
  { id: 'short', label: 'Short Notes' },
  { id: 'detailed', label: 'Detailed Notes' },
  { id: 'definitions', label: 'Important Definitions' },
  { id: 'key_points', label: 'Key Points' },
  { id: 'exam_2m', label: '2-Mark Answer' },
  { id: 'exam_6m', label: '6-Mark Answer' },
  { id: 'exam_12m', label: '12-Mark Answer' },
  { id: 'exam_16m', label: '16-Mark Answer' },
]

export default function NotesPage({ user, providers }) {
  const [notes, setNotes] = useState([])
  const [subjects, setSubjects] = useState([])
  const [documents, setDocuments] = useState([])
  const [selected, setSelected] = useState(null)

  const [topic, setTopic] = useState('')
  const [noteType, setNoteType] = useState('exam_6m')
  const [subjectId, setSubjectId] = useState('')
  const [documentId, setDocumentId] = useState('')
  const [provider, setProvider] = useState(user?.preferred_provider || 'demo')
  const [extra, setExtra] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    Promise.all([api.notes(), api.subjects(), api.documents()])
      .then(([n, s, d]) => {
        setNotes(n)
        setSubjects(s)
        setDocuments(d)
        if (n.length > 0) setSelected(n[0])
      })
      .catch((e) => setError(e.message))
  }, [])

  const handleGenerate = async (e) => {
    e.preventDefault()
    if (!topic.trim()) return
    setError('')
    setLoading(true)
    try {
      const note = await api.generateNote({
        topic: topic.trim(),
        note_type: noteType,
        subject_id: subjectId ? Number(subjectId) : null,
        document_id: documentId ? Number(documentId) : null,
        provider,
        extra_instructions: extra || null,
      })
      setNotes((prev) => [note, ...prev])
      setSelected(note)
      setTopic('')
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  const handleDownload = async (note) => {
    const text = await api.downloadNote(note.id)
    triggerTextDownload(text, `${note.topic.replace(/\s+/g, '_')}_${note.note_type}.md`)
  }

  const handleDelete = async (id) => {
    await api.deleteNote(id)
    setNotes((prev) => prev.filter((n) => n.id !== id))
    if (selected?.id === id) setSelected(null)
  }

  return (
    <div className="grid lg:grid-cols-12 gap-6">
      {/* Generator Form */}
      <div className="lg:col-span-4 space-y-5">
        <form onSubmit={handleGenerate} className="glass-card p-5 space-y-4">
          <div className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-cyan-400" />
            <h2 className="text-sm font-bold text-white">AI Notes Generator</h2>
          </div>

          {error && <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-2.5 text-xs text-rose-300">{error}</div>}

          <div>
            <label className="text-xs text-slate-400 mb-1 block">Topic</label>
            <input
              className="input-field"
              required
              placeholder="e.g., ACID Properties in DBMS"
              value={topic}
              onChange={(e) => setTopic(e.target.value)}
            />
          </div>

          <div>
            <label className="text-xs text-slate-400 mb-1 block">Format / Marks</label>
            <div className="grid grid-cols-2 gap-1.5">
              {NOTE_TYPES.map((t) => (
                <button
                  type="button"
                  key={t.id}
                  onClick={() => setNoteType(t.id)}
                  className={`rounded-lg border px-2.5 py-2 text-[11px] font-semibold transition ${
                    noteType === t.id
                      ? 'border-indigo-500/60 bg-indigo-500/20 text-white'
                      : 'border-slate-800 bg-slate-950/70 text-slate-400 hover:text-slate-200'
                  }`}
                >
                  {t.label}
                </button>
              ))}
            </div>
          </div>

          <div className="grid grid-cols-2 gap-2.5">
            <div>
              <label className="text-xs text-slate-400 mb-1 block">Subject</label>
              <select className="input-field text-xs py-2" value={subjectId} onChange={(e) => setSubjectId(e.target.value)}>
                <option value="">Any Subject</option>
                {subjects.map((s) => (
                  <option key={s.id} value={s.id}>{s.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="text-xs text-slate-400 mb-1 block">Provider</label>
              <select className="input-field text-xs py-2" value={provider} onChange={(e) => setProvider(e.target.value)}>
                {(providers || [{ id: 'demo', name: 'Demo Mode' }]).map((p) => (
                  <option key={p.id} value={p.id}>{p.name}</option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label className="text-xs text-slate-400 mb-1 block">Ground in Uploaded PDF (Optional)</label>
            <select className="input-field text-xs py-2" value={documentId} onChange={(e) => setDocumentId(e.target.value)}>
              <option value="">No PDF attached</option>
              {documents.map((d) => (
                <option key={d.id} value={d.id}>{d.original_filename}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="text-xs text-slate-400 mb-1 block">Extra Instructions</label>
            <textarea
              className="input-field text-xs"
              rows={2}
              placeholder="e.g., Include a comparison table and diagram"
              value={extra}
              onChange={(e) => setExtra(e.target.value)}
            />
          </div>

          <button type="submit" disabled={loading} className="btn-primary w-full">
            <BookOpen className="h-4 w-4" /> {loading ? 'Generating Notes...' : 'Generate Notes'}
          </button>
        </form>

        <div className="glass-card p-4 space-y-2 max-h-80 overflow-y-auto">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 px-1">Saved Notes ({notes.length})</p>
          {notes.map((n) => (
            <div
              key={n.id}
              onClick={() => setSelected(n)}
              className={`cursor-pointer rounded-xl border p-2.5 flex items-center justify-between gap-2 transition ${
                selected?.id === n.id
                  ? 'border-cyan-500/40 bg-cyan-500/10'
                  : 'border-slate-800 bg-slate-950/60 hover:border-slate-700'
              }`}
            >
              <div className="min-w-0">
                <p className="truncate text-xs font-semibold text-white">{n.title}</p>
                <p className="text-[10px] text-slate-400 uppercase mt-0.5">{n.note_type} · {n.provider}</p>
              </div>
              <button
                onClick={(e) => {
                  e.stopPropagation()
                  handleDelete(n.id)
                }}
                className="text-slate-500 hover:text-rose-400"
              >
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </div>
          ))}
        </div>
      </div>

      {/* Note Viewer */}
      <div className="lg:col-span-8 glass-card p-6 min-h-[520px] flex flex-col">
        {!selected ? (
          <div className="flex-1 flex items-center justify-center text-sm text-slate-400">
            Generate or select a note to read and download it.
          </div>
        ) : (
          <>
            <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-slate-800/80 mb-4">
              <div>
                <h3 className="text-base font-bold text-white">{selected.title}</h3>
                <div className="mt-1 flex gap-2 text-[10px] font-semibold">
                  <span className="rounded-full bg-indigo-500/15 px-2.5 py-0.5 text-indigo-300 uppercase">{selected.note_type}</span>
                  <span className="rounded-full bg-slate-800 px-2.5 py-0.5 text-slate-300 uppercase">{selected.provider}</span>
                  {selected.is_demo && (
                    <span className="rounded-full bg-amber-500/15 px-2.5 py-0.5 text-amber-300">DEMO MODE</span>
                  )}
                </div>
              </div>
              <button onClick={() => handleDownload(selected)} className="btn-secondary text-xs">
                <Download className="h-3.5 w-3.5" /> Download .md
              </button>
            </div>
            <div className="flex-1 overflow-y-auto pr-1">
              <MarkdownView content={selected.content} />
            </div>
          </>
        )}
      </div>
    </div>
  )
}
