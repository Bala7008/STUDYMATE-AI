import React, { useState } from 'react'
import { CheckCircle2, KeyRound, Save, ShieldAlert } from 'lucide-react'
import { api } from '../services/api'

export default function SettingsPage({ user, providers, onUserUpdate }) {
  const [form, setForm] = useState({
    full_name: user?.full_name || '',
    major: user?.major || '',
    year_of_study: user?.year_of_study || '',
    preferred_provider: user?.preferred_provider || 'demo',
    daily_goal_minutes: user?.daily_goal_minutes || 120,
  })
  const [saving, setSaving] = useState(false)
  const [saved, setSaved] = useState('')
  const [error, setError] = useState('')

  const handleSave = async (e) => {
    e.preventDefault()
    setSaving(true)
    setError('')
    setSaved('')
    try {
      const updated = await api.updateProfile({
        ...form,
        daily_goal_minutes: Number(form.daily_goal_minutes),
      })
      onUserUpdate(updated)
      setSaved('Profile and AI provider preference saved.')
    } catch (err) {
      setError(err.message)
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="grid lg:grid-cols-2 gap-6">
      {/* Profile Form */}
      <form onSubmit={handleSave} className="glass-card p-6 space-y-4">
        <h2 className="text-base font-bold text-white">Profile &amp; Preferences</h2>
        {error && <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-300">{error}</div>}
        {saved && <div className="rounded-xl border border-emerald-500/40 bg-emerald-500/10 p-3 text-xs text-emerald-300">{saved}</div>}

        <div>
          <label className="text-xs text-slate-400 mb-1 block">Full Name</label>
          <input className="input-field" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
        </div>
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="text-xs text-slate-400 mb-1 block">Major</label>
            <input className="input-field" value={form.major} onChange={(e) => setForm({ ...form, major: e.target.value })} />
          </div>
          <div>
            <label className="text-xs text-slate-400 mb-1 block">Year of Study</label>
            <input className="input-field" value={form.year_of_study} onChange={(e) => setForm({ ...form, year_of_study: e.target.value })} />
          </div>
        </div>
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="text-xs text-slate-400 mb-1 block">Default AI Provider</label>
            <select className="input-field" value={form.preferred_provider} onChange={(e) => setForm({ ...form, preferred_provider: e.target.value })}>
              {(providers || []).map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="text-xs text-slate-400 mb-1 block">Daily Goal (minutes)</label>
            <input type="number" min="15" max="720" className="input-field" value={form.daily_goal_minutes} onChange={(e) => setForm({ ...form, daily_goal_minutes: e.target.value })} />
          </div>
        </div>
        <button type="submit" disabled={saving} className="btn-primary">
          <Save className="h-4 w-4" /> {saving ? 'Saving...' : 'Save Changes'}
        </button>
      </form>

      {/* Secure Server-side AI Provider Status */}
      <div className="glass-card p-6 space-y-4">
        <div className="flex items-center gap-2">
          <KeyRound className="h-4 w-4 text-cyan-400" />
          <h2 className="text-base font-bold text-white">AI Provider Connection Status</h2>
        </div>
        <p className="text-xs text-slate-400 leading-relaxed">
          API keys are never stored or exposed in browser JavaScript. Configure credentials securely in the backend <code className="text-cyan-300">.env</code> file and restart FastAPI.
        </p>

        <div className="space-y-2.5">
          {(providers || []).map((p) => {
            const connected = p.configured
            return (
              <div key={p.id} className="rounded-xl border border-slate-800 bg-slate-950/60 p-3.5 flex items-start justify-between gap-3">
                <div>
                  <p className="text-xs font-bold text-white">{p.name}</p>
                  <p className="text-[11px] text-slate-400 mt-0.5">{p.description}</p>
                  <p className="text-[10px] text-slate-500 mt-1">Model: {p.model}</p>
                </div>
                {connected ? (
                  <span className="shrink-0 inline-flex items-center gap-1 rounded-full bg-emerald-500/15 border border-emerald-500/30 px-2.5 py-0.5 text-[10px] font-semibold text-emerald-300">
                    <CheckCircle2 className="h-3 w-3" /> {p.id === 'demo' ? 'Ready' : 'Connected'}
                  </span>
                ) : (
                  <span className="shrink-0 inline-flex items-center gap-1 rounded-full bg-amber-500/15 border border-amber-500/30 px-2.5 py-0.5 text-[10px] font-semibold text-amber-300">
                    <ShieldAlert className="h-3 w-3" /> Key Missing
                  </span>
                )}
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
}
