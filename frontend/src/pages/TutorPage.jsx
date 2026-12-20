import React, { useEffect, useRef, useState } from 'react'
import { Bot, FileText, Plus, Send, Sparkles, Trash2, User } from 'lucide-react'
import { api } from '../services/api'
import MarkdownView from '../components/MarkdownView'

export default function TutorPage({ user, providers }) {
  const [conversations, setConversations] = useState([])
  const [activeConvId, setActiveConvId] = useState(null)
  const [messages, setMessages] = useState([])
  const [subjects, setSubjects] = useState([])
  const [documents, setDocuments] = useState([])

  const [provider, setProvider] = useState(user?.preferred_provider || 'demo')
  const [subjectId, setSubjectId] = useState('')
  const [documentId, setDocumentId] = useState('')
  const [mode, setMode] = useState('simple')
  const [input, setInput] = useState('')
  const [sending, setSending] = useState(false)
  const [error, setError] = useState('')
  const endRef = useRef(null)

  const loadMeta = async () => {
    try {
      const [c, s, d] = await Promise.all([api.conversations(), api.subjects(), api.documents()])
      setConversations(c)
      setSubjects(s)
      setDocuments(d)
    } catch (e) {
      setError(e.message)
    }
  }

  useEffect(() => {
    loadMeta()
  }, [])

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, sending])

  const selectConversation = async (id) => {
    setActiveConvId(id)
    setError('')
    try {
      const msgs = await api.messages(id)
      setMessages(msgs)
    } catch (e) {
      setError(e.message)
    }
  }

  const startNewChat = () => {
    setActiveConvId(null)
    setMessages([])
    setError('')
  }

  const handleDelete = async (e, id) => {
    e.stopPropagation()
    await api.deleteConversation(id)
    setConversations((prev) => prev.filter((c) => c.id !== id))
    if (activeConvId === id) startNewChat()
  }

  const handleSend = async (e) => {
    e.preventDefault()
    if (!input.trim() || sending) return
    setError('')
    setSending(true)
    const text = input.trim()
    setInput('')
    try {
      const res = await api.sendChat({
        message: text,
        conversation_id: activeConvId,
        subject_id: subjectId ? Number(subjectId) : null,
        document_id: documentId ? Number(documentId) : null,
        provider,
        mode,
      })
      setActiveConvId(res.conversation.id)
      setMessages((prev) => [...prev, res.user_message, res.assistant_message])
      setConversations((prev) => [res.conversation, ...prev.filter((c) => c.id !== res.conversation.id)])
    } catch (err) {
      setError(err.message)
      setInput(text)
    } finally {
      setSending(false)
    }
  }

  return (
    <div className="grid lg:grid-cols-12 gap-5 h-[calc(100vh-8rem)]">
      {/* History Sidebar */}
      <div className="lg:col-span-3 glass-card p-3 flex flex-col overflow-hidden">
        <button onClick={startNewChat} className="btn-primary w-full mb-3">
          <Plus className="h-4 w-4" /> New Chat
        </button>
        <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 px-2 mb-2">
          Conversation History
        </p>
        <div className="flex-1 overflow-y-auto space-y-1">
          {conversations.map((c) => (
            <div
              key={c.id}
              onClick={() => selectConversation(c.id)}
              className={`group flex cursor-pointer items-center justify-between rounded-xl px-3 py-2 text-xs transition ${
                activeConvId === c.id
                  ? 'bg-indigo-500/20 text-white border border-indigo-500/30'
                  : 'text-slate-400 hover:bg-slate-800/70 hover:text-slate-200 border border-transparent'
              }`}
            >
              <span className="truncate flex-1">{c.title}</span>
              <button
                onClick={(e) => handleDelete(e, c.id)}
                className="opacity-0 group-hover:opacity-100 text-slate-500 hover:text-rose-400 ml-2"
                title="Delete"
              >
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </div>
          ))}
          {conversations.length === 0 && (
            <p className="text-xs text-slate-500 text-center py-6">No chats yet.</p>
          )}
        </div>
      </div>

      {/* Main Chat Panel */}
      <div className="lg:col-span-9 glass-card flex flex-col overflow-hidden">
        {/* Controls Toolbar */}
        <div className="border-b border-slate-800/80 p-3 grid grid-cols-2 md:grid-cols-4 gap-2.5 bg-slate-900/60">
          <select className="input-field py-1.5 text-xs" value={provider} onChange={(e) => setProvider(e.target.value)}>
            {(providers || [{ id: 'demo', name: 'Demo Mode', configured: true }]).map((p) => (
              <option key={p.id} value={p.id}>
                {p.name} {p.id !== 'demo' ? (p.configured ? '(Connected)' : '(No Key)') : ''}
              </option>
            ))}
          </select>

          <select className="input-field py-1.5 text-xs" value={subjectId} onChange={(e) => setSubjectId(e.target.value)}>
            <option value="">All Subjects</option>
            {subjects.map((s) => (
              <option key={s.id} value={s.id}>{s.name}</option>
            ))}
          </select>

          <select className="input-field py-1.5 text-xs" value={documentId} onChange={(e) => setDocumentId(e.target.value)}>
            <option value="">No PDF (General AI)</option>
            {documents.map((d) => (
              <option key={d.id} value={d.id}>RAG: {d.original_filename}</option>
            ))}
          </select>

          <select className="input-field py-1.5 text-xs" value={mode} onChange={(e) => setMode(e.target.value)}>
            <option value="simple">Simple Explanation</option>
            <option value="step_by_step">Step-by-Step</option>
            <option value="examples">With Examples</option>
            <option value="exam_ready">Exam-Ready Answer</option>
          </select>
        </div>

        {/* Messages Area */}
        <div className="flex-1 overflow-y-auto p-4 lg:p-6 space-y-4">
          {messages.length === 0 && (
            <div className="flex h-full flex-col items-center justify-center text-center max-w-md mx-auto">
              <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-indigo-500/20 to-cyan-500/20 border border-indigo-500/30 mb-4">
                <Sparkles className="h-7 w-7 text-cyan-400" />
              </div>
              <h3 className="text-base font-bold text-white">Ask StudyMate AI Anything</h3>
              <p className="text-xs text-slate-400 mt-1.5 leading-relaxed">
                Get step-by-step explanations, worked examples, or attach an uploaded PDF above for document-grounded RAG answers with page citations.
              </p>
              <div className="mt-4 flex flex-wrap justify-center gap-2">
                {[
                  'Explain normalization up to BCNF simply',
                  'Compare TCP vs UDP with examples',
                  'Walk through backpropagation step by step',
                ].map((prompt) => (
                  <button
                    key={prompt}
                    onClick={() => setInput(prompt)}
                    className="rounded-xl border border-slate-800 bg-slate-900 px-3 py-1.5 text-xs text-slate-300 hover:border-cyan-500/40 hover:text-white transition"
                  >
                    {prompt}
                  </button>
                ))}
              </div>
            </div>
          )}

          {messages.map((m) => (
            <div key={m.id} className={`flex gap-3 ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
              {m.role !== 'user' && (
                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-indigo-500 to-cyan-500">
                  <Bot className="h-4 w-4 text-white" />
                </div>
              )}
              <div
                className={`max-w-[82%] rounded-2xl px-4 py-3 ${
                  m.role === 'user'
                    ? 'bg-indigo-600 text-white'
                    : 'bg-slate-900 border border-slate-800 text-slate-100'
                }`}
              >
                {m.role !== 'user' && (
                  <div className="mb-2 flex flex-wrap items-center gap-1.5 text-[10px] font-semibold">
                    <span
                      className={`rounded-full px-2 py-0.5 uppercase ${
                        m.is_grounded
                          ? 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/30'
                          : 'bg-indigo-500/15 text-indigo-300 border border-indigo-500/30'
                      }`}
                    >
                      {m.is_grounded ? 'Document-Grounded RAG' : 'General AI'}
                    </span>
                    <span className="rounded-full bg-slate-800 px-2 py-0.5 uppercase text-slate-300">
                      {m.provider}
                    </span>
                    {m.is_demo && (
                      <span className="rounded-full bg-amber-500/15 px-2 py-0.5 text-amber-300 border border-amber-500/30">
                        DEMO MODE
                      </span>
                    )}
                  </div>
                )}

                {m.role === 'user' ? (
                  <p className="text-sm whitespace-pre-wrap">{m.content}</p>
                ) : (
                  <MarkdownView content={m.content} />
                )}

                {m.source_references && m.source_references.length > 0 && (
                  <div className="mt-3 pt-2.5 border-t border-slate-800 space-y-1.5">
                    <p className="text-[11px] font-semibold text-cyan-400 flex items-center gap-1">
                      <FileText className="h-3 w-3" /> Source Document References
                    </p>
                    {m.source_references.map((ref, idx) => (
                      <div key={idx} className="rounded-lg bg-slate-950/70 px-2.5 py-1.5 text-[11px] text-slate-300 border border-slate-800">
                        <span className="font-semibold text-white">{ref.filename}</span> · Page {ref.page_number} · Match {Math.round((ref.score || 0) * 100)}%
                      </div>
                    ))}
                  </div>
                )}
              </div>
              {m.role === 'user' && (
                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-slate-800 text-slate-300">
                  <User className="h-4 w-4" />
                </div>
              )}
            </div>
          ))}
          {sending && (
            <div className="flex items-center gap-2 text-xs text-cyan-400 pl-11">
              <span className="h-2 w-2 rounded-full bg-cyan-400 animate-ping" /> Thinking...
            </div>
          )}
          <div ref={endRef} />
        </div>

        {error && (
          <div className="mx-4 mb-2 rounded-xl border border-rose-500/40 bg-rose-500/10 px-3.5 py-2 text-xs text-rose-300">
            {error}
          </div>
        )}

        <form onSubmit={handleSend} className="border-t border-slate-800/80 p-3 flex gap-2.5 bg-slate-900/50">
          <input
            className="input-field flex-1"
            placeholder="Ask a question, paste a concept, or request examples..."
            value={input}
            onChange={(e) => setInput(e.target.value)}
            disabled={sending}
          />
          <button type="submit" disabled={sending || !input.trim()} className="btn-primary px-5">
            <Send className="h-4 w-4" />
          </button>
        </form>
      </div>
    </div>
  )
}
