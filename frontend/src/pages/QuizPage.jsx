import React, { useEffect, useState } from 'react'
import { CheckCircle2, Play, Sparkles, Trash2, XCircle } from 'lucide-react'
import { api } from '../services/api'

export default function QuizPage({ user, providers }) {
  const [quizzes, setQuizzes] = useState([])
  const [subjects, setSubjects] = useState([])
  const [documents, setDocuments] = useState([])

  const [topic, setTopic] = useState('')
  const [subjectId, setSubjectId] = useState('')
  const [documentId, setDocumentId] = useState('')
  const [difficulty, setDifficulty] = useState('medium')
  const [count, setCount] = useState(5)
  const [types, setTypes] = useState(['mcq', 'true_false', 'short_answer'])
  const [provider, setProvider] = useState(user?.preferred_provider || 'demo')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const [activeQuiz, setActiveQuiz] = useState(null)
  const [answers, setAnswers] = useState({})
  const [result, setResult] = useState(null)
  const [startedAt, setStartedAt] = useState(null)

  useEffect(() => {
    Promise.all([api.quizzes(), api.subjects(), api.documents()])
      .then(([q, s, d]) => {
        setQuizzes(q)
        setSubjects(s)
        setDocuments(d)
      })
      .catch((e) => setError(e.message))
  }, [])

  const toggleType = (t) => {
    setTypes((prev) => (prev.includes(t) ? (prev.length > 1 ? prev.filter((x) => x !== t) : prev) : [...prev, t]))
  }

  const handleGenerate = async (e) => {
    e.preventDefault()
    if (!topic.trim()) return
    setError('')
    setLoading(true)
    try {
      const q = await api.generateQuiz({
        topic: topic.trim(),
        subject_id: subjectId ? Number(subjectId) : null,
        document_id: documentId ? Number(documentId) : null,
        difficulty,
        question_count: Number(count),
        question_types: types,
        provider,
      })
      setQuizzes((prev) => [q, ...prev])
      startQuiz(q)
      setTopic('')
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  const startQuiz = (q) => {
    setActiveQuiz(q)
    setAnswers({})
    setResult(null)
    setStartedAt(Date.now())
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (!activeQuiz) return
    const elapsed = Math.max(10, Math.round((Date.now() - (startedAt || Date.now())) / 1000))
    try {
      const res = await api.submitQuiz(activeQuiz.id, { answers, time_taken_seconds: elapsed })
      setResult(res)
      const updated = await api.quizzes()
      setQuizzes(updated)
    } catch (err) {
      setError(err.message)
    }
  }

  const handleDelete = async (id) => {
    await api.deleteQuiz(id)
    setQuizzes((prev) => prev.filter((q) => q.id !== id))
    if (activeQuiz?.id === id) {
      setActiveQuiz(null)
      setResult(null)
    }
  }

  return (
    <div className="grid lg:grid-cols-12 gap-6">
      {/* Left Config & History */}
      <div className="lg:col-span-4 space-y-5">
        <form onSubmit={handleGenerate} className="glass-card p-5 space-y-3.5">
          <div className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-cyan-400" />
            <h2 className="text-sm font-bold text-white">AI Quiz Generator</h2>
          </div>
          {error && <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-2.5 text-xs text-rose-300">{error}</div>}
          <input className="input-field" required placeholder="Topic (e.g., Operating Systems Deadlocks)" value={topic} onChange={(e) => setTopic(e.target.value)} />
          <div className="grid grid-cols-2 gap-2.5">
            <select className="input-field text-xs py-2" value={subjectId} onChange={(e) => setSubjectId(e.target.value)}>
              <option value="">Any Subject</option>
              {subjects.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
            </select>
            <select className="input-field text-xs py-2" value={difficulty} onChange={(e) => setDifficulty(e.target.value)}>
              <option value="easy">Easy</option>
              <option value="medium">Medium</option>
              <option value="hard">Hard</option>
            </select>
          </div>
          <div className="grid grid-cols-2 gap-2.5">
            <select className="input-field text-xs py-2" value={count} onChange={(e) => setCount(e.target.value)}>
              {[3, 5, 7, 10].map((n) => <option key={n} value={n}>{n} Questions</option>)}
            </select>
            <select className="input-field text-xs py-2" value={provider} onChange={(e) => setProvider(e.target.value)}>
              {(providers || [{ id: 'demo', name: 'Demo Mode' }]).map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </select>
          </div>
          <select className="input-field text-xs py-2" value={documentId} onChange={(e) => setDocumentId(e.target.value)}>
            <option value="">From General Topic (No PDF)</option>
            {documents.map((d) => <option key={d.id} value={d.id}>PDF: {d.original_filename}</option>)}
          </select>
          <div className="flex flex-wrap gap-1.5">
            {[['mcq', 'MCQ'], ['true_false', 'True / False'], ['short_answer', 'Short Answer']].map(([id, label]) => (
              <button
                type="button"
                key={id}
                onClick={() => toggleType(id)}
                className={`rounded-lg border px-2.5 py-1.5 text-[11px] font-semibold ${
                  types.includes(id)
                    ? 'border-cyan-500/50 bg-cyan-500/15 text-cyan-300'
                    : 'border-slate-800 text-slate-500'
                }`}
              >
                {label}
              </button>
            ))}
          </div>
          <button type="submit" disabled={loading} className="btn-primary w-full">
            {loading ? 'Generating Quiz...' : 'Generate & Start Quiz'}
          </button>
        </form>

        <div className="glass-card p-4 space-y-2 max-h-80 overflow-y-auto">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 px-1">My Quizzes ({quizzes.length})</p>
          {quizzes.map((q) => (
            <div key={q.id} className="rounded-xl border border-slate-800 bg-slate-950/60 p-3 flex items-center justify-between gap-2">
              <div className="min-w-0">
                <p className="truncate text-xs font-semibold text-white">{q.title}</p>
                <p className="text-[10px] text-slate-400 mt-0.5">
                  {q.question_count} Qs · {q.difficulty} · Best: {q.best_score !== null ? `${q.best_score}%` : '—'}
                </p>
              </div>
              <div className="flex gap-1.5 shrink-0">
                <button onClick={() => startQuiz(q)} className="rounded-lg bg-indigo-500/20 p-1.5 text-indigo-300 hover:bg-indigo-500/30">
                  <Play className="h-3.5 w-3.5" />
                </button>
                <button onClick={() => handleDelete(q.id)} className="rounded-lg p-1.5 text-slate-500 hover:text-rose-400">
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Right Runner / Results */}
      <div className="lg:col-span-8 glass-card p-6">
        {!activeQuiz ? (
          <div className="h-96 flex items-center justify-center text-sm text-slate-400">
            Generate a new quiz or press Play on an existing quiz to begin.
          </div>
        ) : result ? (
          <div className="space-y-5">
            <div className="rounded-2xl border border-emerald-500/30 bg-gradient-to-r from-emerald-500/10 to-cyan-500/10 p-5 flex flex-wrap items-center justify-between gap-4">
              <div>
                <p className="text-xs font-semibold uppercase text-emerald-300">Performance Summary</p>
                <h3 className="text-2xl font-extrabold text-white mt-1">
                  {result.score_obtained} / {result.total_marks} ({result.percentage}%)
                </h3>
                <p className="text-xs text-slate-300 mt-1">{result.feedback_summary}</p>
              </div>
              <button onClick={() => startQuiz(activeQuiz)} className="btn-secondary text-xs">Retake Quiz</button>
            </div>

            <div className="space-y-3">
              {result.details.map((d, idx) => (
                <div key={d.question_id} className="rounded-xl border border-slate-800 bg-slate-950/60 p-4 space-y-2">
                  <div className="flex items-start justify-between gap-2">
                    <p className="text-sm font-semibold text-white">Q{idx + 1}. {d.question_text}</p>
                    {d.is_correct ? (
                      <CheckCircle2 className="h-5 w-5 text-emerald-400 shrink-0" />
                    ) : (
                      <XCircle className="h-5 w-5 text-rose-400 shrink-0" />
                    )}
                  </div>
                  <p className="text-xs text-slate-400">
                    Your Answer: <span className={d.is_correct ? 'text-emerald-300' : 'text-rose-300'}>{d.user_answer || '(blank)'}</span>
                  </p>
                  <p className="text-xs text-emerald-300">Correct Answer: {d.correct_answer}</p>
                  <p className="text-xs text-slate-300 bg-slate-900 rounded-lg p-2.5 border border-slate-800">
                    <strong>Explanation:</strong> {d.explanation}
                  </p>
                </div>
              ))}
            </div>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-5">
            <div className="flex items-center justify-between border-b border-slate-800 pb-3">
              <div>
                <h3 className="text-base font-bold text-white">{activeQuiz.title}</h3>
                <p className="text-xs text-slate-400">
                  {activeQuiz.question_count} questions · {activeQuiz.difficulty} · {activeQuiz.is_demo ? 'Demo Mode' : activeQuiz.provider}
                </p>
              </div>
            </div>

            <div className="space-y-4">
              {activeQuiz.questions.map((q, idx) => (
                <div key={q.id} className="rounded-xl border border-slate-800 bg-slate-950/60 p-4 space-y-3">
                  <div className="flex items-start justify-between gap-3">
                    <p className="text-sm font-semibold text-white">Q{idx + 1}. {q.question_text}</p>
                    <span className="shrink-0 rounded-full bg-slate-800 px-2 py-0.5 text-[10px] font-semibold uppercase text-slate-300">
                      {q.marks}m
                    </span>
                  </div>

                  {q.question_type === 'short_answer' ? (
                    <textarea
                      rows={2}
                      className="input-field text-xs"
                      placeholder="Write your concise answer..."
                      value={answers[String(q.id)] || ''}
                      onChange={(e) => setAnswers({ ...answers, [String(q.id)]: e.target.value })}
                    />
                  ) : (
                    <div className="grid sm:grid-cols-2 gap-2">
                      {(q.options || []).map((opt) => {
                        const selected = answers[String(q.id)] === opt
                        return (
                          <button
                            type="button"
                            key={opt}
                            onClick={() => setAnswers({ ...answers, [String(q.id)]: opt })}
                            className={`rounded-xl border p-2.5 text-left text-xs transition ${
                              selected
                                ? 'border-indigo-500 bg-indigo-500/20 text-white'
                                : 'border-slate-800 bg-slate-900/70 text-slate-300 hover:border-slate-700'
                            }`}
                          >
                            {opt}
                          </button>
                        )
                      })}
                    </div>
                  )}
                </div>
              ))}
            </div>

            <button type="submit" className="btn-primary px-6">Submit Quiz &amp; View Score</button>
          </form>
        )}
      </div>
    </div>
  )
}
