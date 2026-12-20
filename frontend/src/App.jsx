import React, { useEffect, useState } from 'react'
import { api, getToken, setToken } from './services/api'
import Layout from './components/Layout'
import AuthPage from './pages/AuthPage'
import DashboardPage from './pages/DashboardPage'
import TutorPage from './pages/TutorPage'
import DocumentsPage from './pages/DocumentsPage'
import NotesPage from './pages/NotesPage'
import QuizPage from './pages/QuizPage'
import FlashcardsPage from './pages/FlashcardsPage'
import PlannerPage from './pages/PlannerPage'
import PerformancePage from './pages/PerformancePage'
import SettingsPage from './pages/SettingsPage'

export default function App() {
  const [user, setUser] = useState(null)
  const [providers, setProviders] = useState([])
  const [activePage, setActivePage] = useState('dashboard')
  const [booting, setBooting] = useState(true)

  const loadSession = async () => {
    if (!getToken()) {
      setBooting(false)
      return
    }
    try {
      const [me, prov] = await Promise.all([api.me(), api.providers()])
      setUser(me)
      setProviders(prov.providers || [])
    } catch {
      setToken('')
      setUser(null)
    } finally {
      setBooting(false)
    }
  }

  useEffect(() => {
    loadSession()
  }, [])

  const handleAuthSuccess = async (loggedInUser) => {
    setUser(loggedInUser)
    try {
      const prov = await api.providers()
      setProviders(prov.providers || [])
    } catch {
      setProviders([])
    }
    setActivePage('dashboard')
  }

  const handleLogout = async () => {
    try {
      await api.logout()
    } catch {
      // ignore
    }
    setToken('')
    setUser(null)
  }

  if (booting) {
    return (
      <div className="min-h-screen bg-slate-950 flex items-center justify-center text-sm text-cyan-400">
        Loading StudyMate AI...
      </div>
    )
  }

  if (!user) {
    return <AuthPage onAuthSuccess={handleAuthSuccess} />
  }

  const renderPage = () => {
    switch (activePage) {
      case 'dashboard':
        return <DashboardPage user={user} onNavigate={setActivePage} />
      case 'tutor':
        return <TutorPage user={user} providers={providers} />
      case 'documents':
        return <DocumentsPage user={user} />
      case 'notes':
        return <NotesPage user={user} providers={providers} />
      case 'quizzes':
        return <QuizPage user={user} providers={providers} />
      case 'flashcards':
        return <FlashcardsPage user={user} providers={providers} />
      case 'planner':
        return <PlannerPage />
      case 'performance':
        return <PerformancePage />
      case 'settings':
        return <SettingsPage user={user} providers={providers} onUserUpdate={setUser} />
      default:
        return <DashboardPage user={user} onNavigate={setActivePage} />
    }
  }

  return (
    <Layout
      activePage={activePage}
      onNavigate={setActivePage}
      user={user}
      providers={providers}
      onLogout={handleLogout}
    >
      {renderPage()}
    </Layout>
  )
}
