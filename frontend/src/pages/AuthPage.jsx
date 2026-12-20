import React, { useState } from 'react'
import { ArrowRight, GraduationCap, ShieldCheck, Sparkles, BookOpen, BrainCircuit } from 'lucide-react'
import { api, setToken } from '../services/api'

export default function AuthPage({ onAuthSuccess }) {
  const [mode, setMode] = useState('login')
  const [form, setForm] = useState({
    full_name: '',
    email: '',
    password: '',
    major: '',
    year_of_study: '3rd Year',
  })
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      const data =
        mode === 'login'
          ? await api.login({ email: form.email, password: form.password })
          : await api.register(form)
      setToken(data.access_token)
      onAuthSuccess(data.user)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  const fillDemo = () => {
    setMode('login')
    setForm((f) => ({ ...f, email: 'student@studymate.ai', password: 'StudyMate@123' }))
  }

  return (
    <div className="min-h-screen bg-slate-950 grid lg:grid-cols-2">
      {/* Left Brand Showcase */}
      <div className="hidden lg:flex flex-col justify-between p-12 bg-gradient-to-br from-indigo-950 via-slate-950 to-cyan-950 border-r border-slate-800/80 relative overflow-hidden">
        <div className="flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-indigo-500 to-cyan-500 shadow-lg shadow-indigo-500/30">
            <GraduationCap className="h-6 w-6 text-white" />
          </div>
          <div>
            <p className="text-lg font-extrabold tracking-tight text-white">StudyMate AI</p>
            <p className="text-xs text-cyan-300">Study Smarter. Learn Faster.</p>
          </div>
        </div>

        <div className="space-y-6 max-w-lg">
          <h1 className="text-4xl font-extrabold leading-tight text-white">
            Your personal <span className="text-transparent bg-clip-text bg-gradient-to-r from-indigo-400 to-cyan-400">AI Tutor</span> built for university success.
          </h1>
          <p className="text-slate-300 leading-relaxed">
            Upload lecture PDFs for page-referenced RAG Q&amp;A, craft 2/6/12/16-mark exam answers, practice adaptive quizzes and 3D flashcards, and track every hour of your progress.
          </p>
          <div className="grid grid-cols-2 gap-3 pt-2">
            {[
              [BrainCircuit, 'Multi-Provider AI', 'OpenAI, Claude, Gemini & Demo'],
              [BookOpen, 'Grounded PDF RAG', 'Page-cited answers from notes'],
              [Sparkles, 'Exam Ready Tools', 'Quizzes, Flashcards & Notes'],
              [ShieldCheck, 'Secure by Design', 'Bcrypt auth & key isolation'],
            ].map(([Icon, title, desc]) => (
              <div key={title} className="rounded-xl bg-slate-900/60 border border-slate-800/80 p-3.5">
                <Icon className="h-4 w-4 text-cyan-400 mb-2" />
                <p className="text-xs font-semibold text-white">{title}</p>
                <p className="text-[11px] text-slate-400 mt-0.5">{desc}</p>
              </div>
            ))}
          </div>
        </div>

        <p className="text-xs text-slate-500">
          API keys stay strictly on the server. When keys are absent, StudyMate AI runs in transparent Demo Mode.
        </p>
      </div>

      {/* Right Auth Form */}
      <div className="flex items-center justify-center p-6 sm:p-10">
        <div className="w-full max-w-md glass-card p-7 sm:p-8 shadow-2xl">
          <div className="lg:hidden flex items-center gap-3 mb-6">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-500 to-cyan-500">
              <GraduationCap className="h-5 w-5 text-white" />
            </div>
            <div>
              <p className="text-base font-extrabold text-white">StudyMate AI</p>
              <p className="text-xs text-cyan-400">Study Smarter. Learn Faster.</p>
            </div>
          </div>

          <h2 className="text-2xl font-bold text-white">
            {mode === 'login' ? 'Welcome back' : 'Create student account'}
          </h2>
          <p className="text-sm text-slate-400 mt-1">
            {mode === 'login'
              ? 'Sign in to continue your revision dashboard.'
              : 'Start organizing your subjects, PDFs, and AI tutor chats.'}
          </p>

          <div className="mt-5 grid grid-cols-2 rounded-xl bg-slate-950 p-1 border border-slate-800">
            {['login', 'register'].map((m) => (
              <button
                key={m}
                type="button"
                onClick={() => {
                  setMode(m)
                  setError('')
                }}
                className={`rounded-lg py-2 text-xs font-semibold capitalize transition ${
                  mode === m ? 'bg-indigo-500 text-white shadow' : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                {m === 'login' ? 'Sign In' : 'Register'}
              </button>
            ))}
          </div>

          {error && (
            <div className="mt-4 rounded-xl border border-rose-500/40 bg-rose-500/10 px-3.5 py-2.5 text-xs text-rose-300">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="mt-5 space-y-4">
            {mode === 'register' && (
              <>
                <div>
                  <label className="text-xs font-medium text-slate-300 mb-1 block">Full Name</label>
                  <input
                    className="input-field"
                    required
                    placeholder="e.g., Priya Nair"
                    value={form.full_name}
                    onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                  />
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="text-xs font-medium text-slate-300 mb-1 block">Major</label>
                    <input
                      className="input-field"
                      placeholder="Computer Science"
                      value={form.major}
                      onChange={(e) => setForm({ ...form, major: e.target.value })}
                    />
                  </div>
                  <div>
                    <label className="text-xs font-medium text-slate-300 mb-1 block">Year</label>
                    <select
                      className="input-field"
                      value={form.year_of_study}
                      onChange={(e) => setForm({ ...form, year_of_study: e.target.value })}
                    >
                      <option>1st Year</option>
                      <option>2nd Year</option>
                      <option>3rd Year</option>
                      <option>4th Year</option>
                      <option>Postgraduate</option>
                    </select>
                  </div>
                </div>
              </>
            )}

            <div>
              <label className="text-xs font-medium text-slate-300 mb-1 block">Email Address</label>
              <input
                type="email"
                className="input-field"
                required
                placeholder="student@university.edu"
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
              />
            </div>

            <div>
              <label className="text-xs font-medium text-slate-300 mb-1 block">Password</label>
              <input
                type="password"
                className="input-field"
                required
                minLength={6}
                placeholder="••••••••"
                value={form.password}
                onChange={(e) => setForm({ ...form, password: e.target.value })}
              />
            </div>

            <button type="submit" disabled={loading} className="btn-primary w-full py-3">
              {loading ? 'Please wait...' : mode === 'login' ? 'Sign In' : 'Create Account'}
              <ArrowRight className="h-4 w-4" />
            </button>
          </form>

          <div className="mt-5 pt-4 border-t border-slate-800/80 flex items-center justify-between text-xs">
            <span className="text-slate-400">Try pre-seeded demo student:</span>
            <button type="button" onClick={fillDemo} className="text-cyan-400 font-semibold hover:underline">
              Autofill Demo Login
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}
