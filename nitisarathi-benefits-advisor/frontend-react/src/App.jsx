import { Routes, Route } from 'react-router-dom'
import { useState, useEffect } from 'react'
import { AuthProvider } from './contexts/AuthContext'
import Navbar from './components/Layout/Navbar'
import Sidebar from './components/Layout/Sidebar'
import ChatPage from './pages/ChatPage'
import BrowseSchemesPage from './pages/BrowseSchemesPage'
import SavedPage from './pages/SavedPage'
import ProfilePage from './pages/ProfilePage'
import { createSession } from './services/api'

function App() {
  const [session, setSession] = useState(null)
  const [sessionLoading, setSessionLoading] = useState(true)
  const [language, setLanguage] = useState('en')
  const [sidebarOpen, setSidebarOpen] = useState(true)

  useEffect(() => {
    initSession()
  }, [])

  const initSession = async () => {
    setSessionLoading(true)
    try {
      const newSession = await createSession(language)
      setSession(newSession)
    } catch (error) {
      console.error('Failed to create session:', error)
    } finally {
      setSessionLoading(false)
    }
  }

  const handleNewChat = () => {
    initSession()
  }

  const handleLanguageChange = (lang) => {
    setLanguage(lang)
  }

  return (
    <AuthProvider>
      <div className="min-h-screen bg-bg-light">
        <Navbar />
        <div className="flex">
          <Sidebar
            isOpen={sidebarOpen}
            onToggle={() => setSidebarOpen(!sidebarOpen)}
            language={language}
            onLanguageChange={handleLanguageChange}
            onNewChat={handleNewChat}
          />
          <main className={`flex-1 transition-all duration-300 ${sidebarOpen ? 'ml-64' : 'ml-0'}`}>
            <Routes>
              <Route
                path="/"
                element={
                  <ChatPage
                    session={session}
                    sessionLoading={sessionLoading}
                    language={language}
                    onSessionUpdate={setSession}
                    onStartNewSession={handleNewChat}
                  />
                }
              />
              <Route path="/browse" element={<BrowseSchemesPage />} />
              <Route path="/saved" element={<SavedPage />} />
              <Route path="/profile" element={<ProfilePage />} />
            </Routes>
          </main>
        </div>
      </div>
    </AuthProvider>
  )
}

export default App
