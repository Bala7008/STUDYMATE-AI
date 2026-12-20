import React, { useEffect, useState } from 'react'
import { ChevronLeft, ChevronRight, Layers, RotateCw, Sparkles, Trash2 } from 'lucide-react'
import { api } from '../services/api'

export default function FlashcardsPage({ user, providers }) {
  const [cards, setCards] = useState([])
  const [decks, setDecks] = useState([])
  const [stats, setStats] = useState({})
  const [documents, setDocuments] = useState([])
  const [activeDeck, setActiveDeck] = useState('')
  const [index, setIndex] = useState(0)
  const [flipped, setFlipped] = useState(false)

  const [topic, setTopic] = useState('')
  const [documentId, setDocumentId] = useState('')
  const [sourceNotes, setSourceNotes] = useState('')
  const [count, setCount] = useState(6)
  const [provider, setProvider] = useState(user?.preferred_provider || 'demo')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const load = async (deck = activeDeck) => {
    try {
      const [fc, docs] = await Promise.all([api.flashcards(deck), api.documents()])
      setCards(fc.cards)
      setDecks(fc.decks)
      setStats(fc.stats)
      setDocuments(docs)
      setIndex(0)
      setFlipped(false)
    } catch (e) {
      setError(e.message)
    }
  }

  useEffect(() => {
    load('')
  }, [])

  const handleGenerate = async (e) => {
    e.preventDefault()
    if (!topic.trim()) return
    setError('')
    setLoading(true)
    try {
      await api.generateFlashcards({
        topic: topic.trim(),
        deck_name: topic.trim(),
        count: Number(count),
        document_id: documentId ? Number(documentId) : null,
        source_notes: sourceNotes || null,
        provider,
      })
      setTopic('')
      setSourceNotes('')
      await load('')
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  const handleReview = async (difficulty) => {
    const card = cards[index]
    if (!card) return
    try {
      const updated = await api.reviewFlashcard(card.id, difficulty)
      const nextCards = cards.map((c) => (c.id === updated.id ? updated : c))
      setCards(nextCards)
      setFlipped(false)
      setIndex((i) => (i + 1) % nextCards.length)
      const refreshed = await api.flashcards(activeDeck)
      setStats(refreshed.stats)
    } catch (err) {
      setError(err.message)
    }
  }

  const handleDelete = async (id) => {
    await api.deleteFlashcard(id)
    await load(activeDeck)
  }

  const current = cards[index]

  return (
    <div className="grid lg:grid-cols-12 gap-6">
      {/* Left Generator */}
      <div className="lg:col-span-4 space-y-5">
        <form onSubmit={handleGenerate} className="glass-card p-5 space-y-3.5">
          <div className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-cyan-400" />
            <h2 className="text-sm font-bold text-white">Generate Flashcards</h2>
          </div>
          {error && <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-2 text-xs text-rose-300">{error}</div>}
          <input className="input-field" required placeholder="Topic / Deck Name" value={topic} onChange={(e) => setTopic(e.target.value)} />
          <div className="grid grid-cols-2 gap-2.5">
            <select className="input-field text-xs py-2" value={count} onChange={(e) => setCount(e.target.value)}>
              {[4, 6, 8, 12].map((n) => <option key={n} value={n}>{n} Cards</option>)}
            </select>
            <select className="input-field text-xs py-2" value={provider} onChange={(e) => setProvider(e.target.value)}>
              {(providers || [{ id: 'demo', name: 'Demo Mode' }]).map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </select>
          </div>
          <select className="input-field text-xs py-2" value={documentId} onChange={(e) => setDocumentId(e.target.value)}>
            <option value="">From Topic / Notes Below</option>
            {documents.map((d) => <option key={d.id} value={d.id}>PDF: {d.original_filename}</option>)}
          </select>
          <textarea
            className="input-field text-xs"
            rows={3}
            placeholder="Optional: Paste notes to convert directly into flashcards..."
            value={sourceNotes}
            onChange={(e) => setSourceNotes(e.target.value)}
          />
          <button type="submit" disabled={loading} className="btn-primary w-full">
            <Layers className="h-4 w-4" /> {loading ? 'Creating...' : 'Create Flashcards'}
          </button>
        </form>

        {/* Mastery Summary */}
        <div className="glass-card p-5 space-y-3">
          <p className="text-xs font-bold text-white">Revision Progress</p>
          <div className="grid grid-cols-3 gap-2 text-center">
            <div className="rounded-xl bg-emerald-500/10 border border-emerald-500/20 p-2">
              <p className="text-lg font-bold text-emerald-300">{stats.easy ?? 0}</p>
              <p className="text-[10px] text-slate-400">Easy</p>
            </div>
            <div className="rounded-xl bg-amber-500/10 border border-amber-500/20 p-2">
              <p className="text-lg font-bold text-amber-300">{stats.medium ?? 0}</p>
              <p className="text-[10px] text-slate-400">Medium</p>
            </div>
            <div className="rounded-xl bg-rose-500/10 border border-rose-500/20 p-2">
              <p className="text-lg font-bold text-rose-300">{stats.hard ?? 0}</p>
              <p className="text-[10px] text-slate-400">Hard</p>
            </div>
          </div>
          <div>
            <div className="flex justify-between text-[11px] text-slate-400 mb-1">
              <span>Average Mastery</span>
              <span className="text-white font-semibold">{stats.avg_mastery ?? 0}%</span>
            </div>
            <div className="h-2 rounded-full bg-slate-800 overflow-hidden">
              <div className="h-full bg-gradient-to-r from-indigo-500 to-emerald-400" style={{ width: `${stats.avg_mastery ?? 0}%` }} />
            </div>
          </div>
        </div>
      </div>

      {/* Right 3D Flip Deck */}
      <div className="lg:col-span-8 glass-card p-6 flex flex-col justify-between gap-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap gap-2">
            <button
              onClick={() => {
                setActiveDeck('')
                load('')
              }}
              className={`rounded-full px-3 py-1 text-xs font-medium border ${
                activeDeck === '' ? 'border-cyan-500/50 bg-cyan-500/15 text-cyan-300' : 'border-slate-800 text-slate-400'
              }`}
            >
              All Decks
            </button>
            {decks.map((d) => (
              <button
                key={d}
                onClick={() => {
                  setActiveDeck(d)
                  load(d)
                }}
                className={`rounded-full px-3 py-1 text-xs font-medium border ${
                  activeDeck === d ? 'border-cyan-500/50 bg-cyan-500/15 text-cyan-300' : 'border-slate-800 text-slate-400'
                }`}
              >
                {d}
              </button>
            ))}
          </div>
          {current && (
            <span className="text-xs text-slate-400">
              Card {index + 1} of {cards.length}
            </span>
          )}
        </div>

        {!current ? (
          <div className="h-72 flex items-center justify-center text-sm text-slate-400">
            No flashcards in this deck yet. Generate some on the left!
          </div>
        ) : (
          <>
            <div
              onClick={() => setFlipped((f) => !f)}
              className="perspective-1000 cursor-pointer h-72 w-full"
            >
              <div
                className={`relative h-full w-full transition-transform duration-500 transform-style-3d ${
                  flipped ? 'rotate-y-180' : ''
                }`}
              >
                {/* Front */}
                <div className="backface-hidden absolute inset-0 rounded-2xl border border-indigo-500/30 bg-gradient-to-br from-slate-900 via-indigo-950/50 to-slate-900 p-8 flex flex-col items-center justify-center text-center shadow-xl">
                  <span className="rounded-full bg-indigo-500/20 px-3 py-1 text-[10px] font-semibold uppercase text-indigo-300 mb-4">
                    {current.deck_name} · Question
                  </span>
                  <p className="text-lg font-bold text-white leading-relaxed">{current.front_question}</p>
                  <p className="mt-6 text-xs text-slate-400 inline-flex items-center gap-1.5">
                    <RotateCw className="h-3.5 w-3.5" /> Click card to reveal answer
                  </p>
                </div>

                {/* Back */}
                <div className="backface-hidden rotate-y-180 absolute inset-0 rounded-2xl border border-cyan-500/30 bg-gradient-to-br from-slate-900 via-cyan-950/50 to-slate-900 p-8 flex flex-col items-center justify-center text-center shadow-xl">
                  <span className="rounded-full bg-cyan-500/20 px-3 py-1 text-[10px] font-semibold uppercase text-cyan-300 mb-4">
                    Answer · Mastery {current.mastery_score}%
                  </span>
                  <p className="text-base font-medium text-slate-100 leading-relaxed">{current.back_answer}</p>
                </div>
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex gap-2">
                <button
                  onClick={() => {
                    setFlipped(false)
                    setIndex((i) => (i - 1 + cards.length) % cards.length)
                  }}
                  className="btn-secondary p-2"
                >
                  <ChevronLeft className="h-4 w-4" />
                </button>
                <button
                  onClick={() => {
                    setFlipped(false)
                    setIndex((i) => (i + 1) % cards.length)
                  }}
                  className="btn-secondary p-2"
                >
                  <ChevronRight className="h-4 w-4" />
                </button>
                <button onClick={() => handleDelete(current.id)} className="btn-secondary p-2 hover:text-rose-400">
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>

              <div className="flex gap-2">
                <button onClick={() => handleReview('easy')} className="rounded-xl bg-emerald-500/15 border border-emerald-500/30 px-4 py-2 text-xs font-semibold text-emerald-300 hover:bg-emerald-500/25">
                  Easy (5d)
                </button>
                <button onClick={() => handleReview('medium')} className="rounded-xl bg-amber-500/15 border border-amber-500/30 px-4 py-2 text-xs font-semibold text-amber-300 hover:bg-amber-500/25">
                  Medium (2d)
                </button>
                <button onClick={() => handleReview('hard')} className="rounded-xl bg-rose-500/15 border border-rose-500/30 px-4 py-2 text-xs font-semibold text-rose-300 hover:bg-rose-500/25">
                  Hard (8h)
                </button>
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  )
}
