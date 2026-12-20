import React, { useEffect, useState } from 'react'
import { CalendarDays, CheckCircle2, Plus, Sparkles, Trash2 } from 'lucide-react'
import { api } from '../services/api'

export default function PlannerPage() {
  const [subjects, setSubjects] = useState([])
  const [plans, setPlans] = useState([])
  const [sessions, setSessions] = useState([])
  const [error, setError] = useState('')
  const [msg, setMsg] = useState('')

  const [newSubj, setNewSubj] = useState({ name: '', code: '', color_hex: '#6366F1' })
  const [newPlan, setNewPlan] = useState({ title: '', subject_id: '', target_hours: 4, priority: 'high', deadline: '' })
  const [sched, setSched] = useState({ subject_id: '', exam_date: '', topics: '', daily_minutes: 90 })

  const load = async () => {
    try {
      const [s, p, sess] = await Promise.all([api.subjects(), api.plans(), api.sessions()])
      setSubjects(s)
      setPlans(p)
      setSessions(sess)
    } catch (e) {
      setError(e.message)
    }
  }

  useEffect(() => {
    load()
  }, [])

  const addSubject = async (e) => {
    e.preventDefault()
    if (!newSubj.name.trim()) return
    try {
      await api.createSubject(newSubj)
      setNewSubj({ name: '', code: '', color_hex: '#6366F1' })
      await load()
    } catch (err) {
      setError(err.message)
    }
  }

  const addPlan = async (e) => {
    e.preventDefault()
    if (!newPlan.title.trim()) return
    try {
      await api.createPlan({
        ...newPlan,
        subject_id: newPlan.subject_id ? Number(newPlan.subject_id) : null,
        target_hours: Number(newPlan.target_hours),
        deadline: newPlan.deadline || null,
      })
      setNewPlan({ title: '', subject_id: '', target_hours: 4, priority: 'high', deadline: '' })
      await load()
    } catch (err) {
      setError(err.message)
    }
  }

  const bumpHours = async (plan) => {
    await api.updatePlan(plan.id, { completed_hours: Math.min(plan.target_hours, +(plan.completed_hours + 1).toFixed(1)) })
    await load()
  }

  const completeSession = async (s) => {
    await api.updateSession(s.id, { status: 'completed' })
    await load()
  }

  const genSchedule = async (e) => {
    e.preventDefault()
    setError('')
    setMsg('')
    const topicList = sched.topics.split(',').map((t) => t.trim()).filter(Boolean)
    if (!topicList.length || !sched.exam_date) return
    try {
      const res = await api.generateSchedule({
        subject_id: sched.subject_id ? Number(sched.subject_id) : null,
        exam_date: sched.exam_date,
        topics: topicList,
        daily_minutes: Number(sched.daily_minutes),
      })
      setMsg(`Created ${res.sessions_created.length} revision sessions up to ${res.exam_date}.`)
      setSched({ subject_id: '', exam_date: '', topics: '', daily_minutes: 90 })
      await load()
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <div className="space-y-6">
      {error && <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-300">{error}</div>}
      {msg && <div className="rounded-xl border border-emerald-500/40 bg-emerald-500/10 p-3 text-xs text-emerald-300">{msg}</div>}

      {/* Subjects Row */}
      <div className="glass-card p-5 space-y-4">
        <h2 className="text-sm font-bold text-white">Subjects</h2>
        <div className="flex flex-wrap gap-2">
          {subjects.map((s) => (
            <div key={s.id} className="inline-flex items-center gap-2 rounded-full border border-slate-800 bg-slate-950 px-3 py-1.5 text-xs">
              <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: s.color_hex }} />
              <span className="text-white font-medium">{s.name}</span>
              {s.code && <span className="text-slate-500">{s.code}</span>}
              <button onClick={() => api.deleteSubject(s.id).then(load)} className="text-slate-500 hover:text-rose-400">
                <Trash2 className="h-3 w-3" />
              </button>
            </div>
          ))}
        </div>
        <form onSubmit={addSubject} className="grid sm:grid-cols-4 gap-2.5">
          <input className="input-field text-xs py-2 sm:col-span-2" placeholder="Add new subject..." value={newSubj.name} onChange={(e) => setNewSubj({ ...newSubj, name: e.target.value })} />
          <input className="input-field text-xs py-2" placeholder="Code (e.g., CS405)" value={newSubj.code} onChange={(e) => setNewSubj({ ...newSubj, code: e.target.value })} />
          <button className="btn-secondary text-xs"><Plus className="h-3.5 w-3.5" /> Add Subject</button>
        </form>
      </div>

      {/* Goals + Auto Revision Generator */}
      <div className="grid lg:grid-cols-2 gap-6">
        <div className="glass-card p-5 space-y-4">
          <h3 className="text-sm font-bold text-white">Study Goals &amp; Deadlines</h3>
          <form onSubmit={addPlan} className="space-y-2.5">
            <input className="input-field text-xs py-2" required placeholder="Goal title (e.g., Complete Unit 3 Notes)" value={newPlan.title} onChange={(e) => setNewPlan({ ...newPlan, title: e.target.value })} />
            <div className="grid grid-cols-3 gap-2">
              <input type="number" min="1" step="0.5" className="input-field text-xs py-2" value={newPlan.target_hours} onChange={(e) => setNewPlan({ ...newPlan, target_hours: e.target.value })} placeholder="Hours" />
              <select className="input-field text-xs py-2" value={newPlan.priority} onChange={(e) => setNewPlan({ ...newPlan, priority: e.target.value })}>
                <option value="high">High</option>
                <option value="medium">Medium</option>
                <option value="low">Low</option>
              </select>
              <input type="date" className="input-field text-xs py-2" value={newPlan.deadline} onChange={(e) => setNewPlan({ ...newPlan, deadline: e.target.value })} />
            </div>
            <button className="btn-primary w-full text-xs"><Plus className="h-3.5 w-3.5" /> Create Study Goal</button>
          </form>

          <div className="space-y-2.5 max-h-72 overflow-y-auto pt-2">
            {plans.map((p) => {
              const pct = p.target_hours > 0 ? Math.min(100, Math.round((p.completed_hours / p.target_hours) * 100)) : 0
              return (
                <div key={p.id} className="rounded-xl border border-slate-800 bg-slate-950/60 p-3">
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-xs font-semibold text-white truncate">{p.title}</p>
                    <div className="flex gap-1.5 shrink-0">
                      {p.status !== 'completed' && (
                        <button onClick={() => bumpHours(p)} className="rounded-lg bg-emerald-500/15 px-2 py-0.5 text-[10px] font-semibold text-emerald-300">
                          +1h
                        </button>
                      )}
                      <button onClick={() => api.deletePlan(p.id).then(load)} className="text-slate-500 hover:text-rose-400">
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                  <div className="mt-2 h-1.5 rounded-full bg-slate-800 overflow-hidden">
                    <div className="h-full bg-gradient-to-r from-indigo-500 to-cyan-400" style={{ width: `${pct}%` }} />
                  </div>
                  <div className="mt-1 flex justify-between text-[11px] text-slate-400">
                    <span>{p.completed_hours}/{p.target_hours}h · {p.status}</span>
                    <span>{p.deadline ? `Due ${p.deadline}` : 'No deadline'}</span>
                  </div>
                </div>
              )
            })}
          </div>
        </div>

        <div className="space-y-6">
          <form onSubmit={genSchedule} className="glass-card p-5 space-y-3">
            <div className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-cyan-400" />
              <h3 className="text-sm font-bold text-white">Auto-Generate Revision Schedule</h3>
            </div>
            <div className="grid grid-cols-2 gap-2.5">
              <input type="date" required className="input-field text-xs py-2" value={sched.exam_date} onChange={(e) => setSched({ ...sched, exam_date: e.target.value })} />
              <input type="number" min="30" max="360" className="input-field text-xs py-2" value={sched.daily_minutes} onChange={(e) => setSched({ ...sched, daily_minutes: e.target.value })} placeholder="Min / session" />
            </div>
            <input className="input-field text-xs py-2" required placeholder="Comma-separated topics (e.g., Trees, Graphs, DP)" value={sched.topics} onChange={(e) => setSched({ ...sched, topics: e.target.value })} />
            <button type="submit" className="btn-primary w-full text-xs">
              <CalendarDays className="h-3.5 w-3.5" /> Generate Schedule
            </button>
          </form>

          <div className="glass-card p-5 space-y-3">
            <h3 className="text-sm font-bold text-white">Scheduled Study Sessions ({sessions.length})</h3>
            <div className="space-y-2 max-h-60 overflow-y-auto">
              {sessions.map((s) => (
                <div key={s.id} className="rounded-xl border border-slate-800 bg-slate-950/60 p-3 flex items-center justify-between gap-2">
                  <div className="min-w-0">
                    <p className="truncate text-xs font-semibold text-white">{s.title}</p>
                    <p className="text-[11px] text-slate-400 mt-0.5">
                      {s.scheduled_start.replace('T', ' ').slice(0, 16)} · {s.duration_minutes}m · {s.status}
                    </p>
                  </div>
                  {s.status !== 'completed' ? (
                    <button onClick={() => completeSession(s)} className="rounded-lg bg-emerald-500/15 p-1.5 text-emerald-300 hover:bg-emerald-500/25" title="Mark Completed">
                      <CheckCircle2 className="h-4 w-4" />
                    </button>
                  ) : (
                    <span className="text-[10px] font-semibold text-emerald-400 uppercase">Done</span>
                  )}
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
