import React, { useEffect, useState } from 'react'
import {
  ArrowRight,
  Award,
  BookOpen,
  CalendarClock,
  Clock,
  FileText,
  Flame,
  MessageSquare,
  Sparkles,
  Target,
} from 'lucide-react'
import { api } from '../services/api'
import { WeeklyActivityChart } from '../components/Charts'

export default function DashboardPage({ user, onNavigate }) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    api
      .dashboard()
      .then(setData)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false))
  }, [])

  if (loading) {
    return (
      <div className="grid grid-cols-1 md:grid-cols-5 gap-4 animate-pulse">
        {Array.from({ length: 5 }).map((_, i) => (
          <div key={i} className="h-28 rounded-2xl bg-slate-900/80 border border-slate-800" />
        ))}
      </div>
    )
  }

  if (error) {
    return <div className="glass-card p-6 text-sm text-rose-300">{error}</div>
  }

  const c = data?.cards || {}
  const kpis = [
    { label: 'Total Study Hours', value: `${c.total_study_hours ?? 0}h`, icon: Clock, color: 'text-indigo-400 bg-indigo-500/15' },
    { label: 'Documents Uploaded', value: c.documents_uploaded ?? 0, icon: FileText, color: 'text-cyan-400 bg-cyan-500/15' },
    { label: 'Quizzes Completed', value: c.quizzes_completed ?? 0, icon: Sparkles, color: 'text-violet-400 bg-violet-500/15' },
    { label: 'Average Score', value: `${c.average_score ?? 0}%`, icon: Award, color: 'text-emerald-400 bg-emerald-500/15' },
    { label: 'Study Streak', value: `${c.study_streak ?? 0} days`, icon: Flame, color: 'text-amber-400 bg-amber-500/15' },
  ]

  return (
    <div className="space-y-6">
      {/* Welcome Banner */}
      <div className="relative overflow-hidden rounded-2xl border border-indigo-500/25 bg-gradient-to-r from-indigo-950/90 via-slate-900 to-cyan-950/80 p-6 lg:p-7">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-cyan-400">
              Study Smarter. Learn Faster.
            </p>
            <h2 className="mt-1 text-2xl font-extrabold text-white">
              Welcome back, {user?.full_name?.split(' ')[0] || 'Student'}!
            </h2>
            <p className="mt-1 text-sm text-slate-300 max-w-xl">
              You have studied <span className="font-semibold text-white">{c.topics_studied ?? 0} topics</span> and revised{' '}
              <span className="font-semibold text-white">{c.flashcards_revised ?? 0} flashcards</span>. Keep your{' '}
              <span className="font-semibold text-amber-300">{c.study_streak ?? 0}-day streak</span> alive today.
            </p>
          </div>
          <div className="flex flex-wrap gap-2.5">
            <button onClick={() => onNavigate('tutor')} className="btn-primary">
              <MessageSquare className="h-4 w-4" /> Ask AI Tutor
            </button>
            <button onClick={() => onNavigate('documents')} className="btn-secondary">
              <FileText className="h-4 w-4" /> Upload PDF
            </button>
          </div>
        </div>
      </div>

      {/* 5 Dashboard KPI Cards */}
      <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-5 gap-4">
        {kpis.map(({ label, value, icon: Icon, color }) => (
          <div key={label} className="glass-card p-4 hover:border-slate-700 transition">
            <div className={`inline-flex h-9 w-9 items-center justify-center rounded-xl ${color}`}>
              <Icon className="h-4 w-4" />
            </div>
            <p className="mt-3 text-2xl font-extrabold text-white">{value}</p>
            <p className="text-xs text-slate-400 mt-0.5">{label}</p>
          </div>
        ))}
      </div>

      {/* Chart + Continue Learning */}
      <div className="grid lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 glass-card p-5">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="text-sm font-bold text-white">Weekly Study Activity</h3>
              <p className="text-xs text-slate-400">Daily minutes logged over the last 7 days</p>
            </div>
            <button
              onClick={() => onNavigate('performance')}
              className="text-xs font-semibold text-cyan-400 hover:underline inline-flex items-center gap-1"
            >
              Full Analytics <ArrowRight className="h-3 w-3" />
            </button>
          </div>
          <WeeklyActivityChart data={data?.weekly_activity || []} />
        </div>

        <div className="glass-card p-5 flex flex-col justify-between">
          <div>
            <h3 className="text-sm font-bold text-white mb-1">Continue Learning</h3>
            <p className="text-xs text-slate-400 mb-4">Jump straight back into your study workflow</p>
            <div className="space-y-2.5">
              {[
                { label: 'Generate 2/6/12/16-Mark Notes', sub: `${c.notes_generated ?? 0} saved notes`, page: 'notes', icon: BookOpen },
                { label: 'Practice Adaptive Quiz', sub: `${c.quizzes_completed ?? 0} attempts logged`, page: 'quizzes', icon: Target },
                { label: 'Flip Revision Flashcards', sub: `${c.flashcards_revised ?? 0} reviews completed`, page: 'flashcards', icon: Sparkles },
                { label: 'Review Study Schedule', sub: `${(data?.upcoming_tasks || []).length} active goals`, page: 'planner', icon: CalendarClock },
              ].map(({ label, sub, page, icon: Icon }) => (
                <button
                  key={page}
                  onClick={() => onNavigate(page)}
                  className="flex w-full items-center gap-3 rounded-xl border border-slate-800/80 bg-slate-950/60 p-3 text-left hover:border-indigo-500/40 hover:bg-slate-900 transition"
                >
                  <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-indigo-500/15 text-indigo-300">
                    <Icon className="h-4 w-4" />
                  </div>
                  <div className="flex-1 min-w-0">
                    <p className="text-xs font-semibold text-white truncate">{label}</p>
                    <p className="text-[11px] text-slate-400">{sub}</p>
                  </div>
                  <ArrowRight className="h-3.5 w-3.5 text-slate-500" />
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Recent Conversations & Upcoming Tasks */}
      <div className="grid lg:grid-cols-2 gap-6">
        <div className="glass-card p-5">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-bold text-white">Recent Conversations</h3>
            <button onClick={() => onNavigate('tutor')} className="text-xs text-cyan-400 hover:underline">
              Open Tutor
            </button>
          </div>
          {(data?.recent_conversations || []).length === 0 ? (
            <p className="text-xs text-slate-400 py-6 text-center">No conversations yet. Ask your AI Tutor a question!</p>
          ) : (
            <div className="space-y-2">
              {data.recent_conversations.map((conv) => (
                <button
                  key={conv.id}
                  onClick={() => onNavigate('tutor')}
                  className="flex w-full items-center justify-between rounded-xl border border-slate-800/80 bg-slate-950/50 px-3.5 py-2.5 text-left hover:border-slate-700 transition"
                >
                  <div className="min-w-0">
                    <p className="truncate text-xs font-semibold text-slate-100">{conv.title}</p>
                    <p className="text-[11px] text-slate-500 mt-0.5 capitalize">Provider: {conv.provider}</p>
                  </div>
                  <MessageSquare className="h-3.5 w-3.5 text-cyan-400 shrink-0 ml-2" />
                </button>
              ))}
            </div>
          )}
        </div>

        <div className="glass-card p-5">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-bold text-white">Upcoming Study Tasks</h3>
            <button onClick={() => onNavigate('planner')} className="text-xs text-cyan-400 hover:underline">
              Open Planner
            </button>
          </div>
          {(data?.upcoming_tasks || []).length === 0 ? (
            <p className="text-xs text-slate-400 py-6 text-center">All caught up! Add a new study goal in Study Planner.</p>
          ) : (
            <div className="space-y-2.5">
              {data.upcoming_tasks.map((task) => {
                const pct = task.target_hours > 0 ? Math.min(100, Math.round((task.completed_hours / task.target_hours) * 100)) : 0
                return (
                  <div key={task.id} className="rounded-xl border border-slate-800/80 bg-slate-950/50 p-3">
                    <div className="flex items-center justify-between gap-2">
                      <p className="text-xs font-semibold text-white truncate">{task.title}</p>
                      <span
                        className={`rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase ${
                          task.priority === 'high'
                            ? 'bg-rose-500/15 text-rose-300'
                            : task.priority === 'medium'
                            ? 'bg-amber-500/15 text-amber-300'
                            : 'bg-emerald-500/15 text-emerald-300'
                        }`}
                      >
                        {task.priority}
                      </span>
                    </div>
                    <div className="mt-2 h-1.5 rounded-full bg-slate-800 overflow-hidden">
                      <div className="h-full bg-gradient-to-r from-indigo-500 to-cyan-400" style={{ width: `${pct}%` }} />
                    </div>
                    <div className="mt-1.5 flex items-center justify-between text-[11px] text-slate-400">
                      <span>{task.completed_hours}/{task.target_hours}h completed ({pct}%)</span>
                      <span>{task.deadline ? `Due ${task.deadline}` : 'No deadline'}</span>
                    </div>
                  </div>
                )
              })}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
