import React, { useEffect, useState } from 'react'
import { Award, BookOpen, Clock, Layers, Sparkles, TrendingUp } from 'lucide-react'
import { api } from '../services/api'
import { FlashcardBarChart, QuizScoreTrendChart, WeeklyActivityChart } from '../components/Charts'

export default function PerformancePage() {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    api.dashboard().then(setData).catch((e) => setError(e.message))
  }, [])

  if (error) return <div className="glass-card p-6 text-sm text-rose-300">{error}</div>
  if (!data) return <div className="glass-card p-6 text-sm text-slate-400">Loading analytics...</div>

  const c = data.cards || {}

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3.5">
        {[
          { label: 'Study Hours', val: `${c.total_study_hours}h`, icon: Clock },
          { label: 'Quizzes Done', val: c.quizzes_completed, icon: Sparkles },
          { label: 'Avg Score', val: `${c.average_score}%`, icon: Award },
          { label: 'Topics Studied', val: c.topics_studied, icon: BookOpen },
          { label: 'Cards Revised', val: c.flashcards_revised, icon: Layers },
          { label: 'Study Streak', val: `${c.study_streak}d`, icon: TrendingUp },
        ].map(({ label, val, icon: Icon }) => (
          <div key={label} className="glass-card p-4">
            <Icon className="h-4 w-4 text-cyan-400 mb-2" />
            <p className="text-xl font-extrabold text-white">{val}</p>
            <p className="text-[11px] text-slate-400">{label}</p>
          </div>
        ))}
      </div>

      <div className="grid lg:grid-cols-2 gap-6">
        <div className="glass-card p-5">
          <h3 className="text-sm font-bold text-white mb-1">Weekly Study Minutes</h3>
          <p className="text-xs text-slate-400 mb-4">Consistent daily focus builds exam confidence</p>
          <WeeklyActivityChart data={data.weekly_activity} />
        </div>
        <div className="glass-card p-5">
          <h3 className="text-sm font-bold text-white mb-1">Quiz Score Trend</h3>
          <p className="text-xs text-slate-400 mb-4">Daily average quiz performance (%)</p>
          <QuizScoreTrendChart data={data.weekly_activity} />
        </div>
      </div>

      <div className="grid lg:grid-cols-2 gap-6">
        <div className="glass-card p-5">
          <h3 className="text-sm font-bold text-white mb-1">Flashcards Revised</h3>
          <p className="text-xs text-slate-400 mb-4">Active recall cards flipped per day</p>
          <FlashcardBarChart data={data.weekly_activity} />
        </div>
        <div className="glass-card p-5">
          <h3 className="text-sm font-bold text-white mb-3">Subject Breakdown</h3>
          <div className="space-y-3">
            {(data.subject_breakdown || []).map((s) => (
              <div key={s.id} className="flex items-center justify-between rounded-xl border border-slate-800 bg-slate-950/60 p-3">
                <div className="flex items-center gap-3">
                  <span className="h-3 w-3 rounded-full" style={{ backgroundColor: s.color }} />
                  <div>
                    <p className="text-xs font-semibold text-white">{s.name}</p>
                    <p className="text-[11px] text-slate-400">{s.documents} docs · {s.flashcards} flashcards</p>
                  </div>
                </div>
                <span className="text-xs font-bold text-cyan-300">{s.hours}h logged</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}
