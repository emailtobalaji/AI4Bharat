import { Plus, Globe, User, ExternalLink, ChevronLeft, ChevronRight } from 'lucide-react'
import { Link } from 'react-router-dom'

const languages = [
  { code: 'en', name: 'English', native: 'English' },
  { code: 'hi', name: 'Hindi', native: 'हिन्दी' },
  { code: 'mr', name: 'Marathi', native: 'मराठी' }
]

const quickLinks = [
  { label: 'Browse All Schemes', path: '/browse', icon: ExternalLink },
  { label: 'Saved Schemes', path: '/saved', icon: ExternalLink }
]

function Sidebar({ isOpen, onToggle, language, onLanguageChange, onNewChat }) {
  if (!isOpen) {
    return (
      <button
        onClick={onToggle}
        className="fixed left-0 top-1/2 -translate-y-1/2 bg-white shadow-md p-2 rounded-r-lg z-40 hover:bg-gray-50"
      >
        <ChevronRight size={20} className="text-text-muted" />
      </button>
    )
  }

  return (
    <aside className="w-64 bg-white border-r border-border-light h-[calc(100vh-4rem)] fixed left-0 top-16 overflow-y-auto">
      <div className="p-4 flex flex-col h-full">
        {/* Toggle Button */}
        <button
          onClick={onToggle}
          className="absolute right-2 top-4 p-1 rounded hover:bg-gray-100"
        >
          <ChevronLeft size={18} className="text-text-muted" />
        </button>

        {/* New Chat Button */}
        <button
          onClick={onNewChat}
          className="w-full flex items-center justify-center gap-2 bg-primary-orange text-white py-3 px-4 rounded-xl font-medium hover:bg-primary-orange-dark transition-colors mb-6"
        >
          <Plus size={20} />
          <span>New Chat</span>
        </button>

        {/* Language Selector */}
        <div className="mb-6">
          <label className="flex items-center gap-2 text-sm text-text-muted mb-2">
            <Globe size={16} />
            <span>Language</span>
          </label>
          <select
            value={language}
            onChange={(e) => onLanguageChange(e.target.value)}
            className="w-full px-3 py-2 border border-border-light rounded-lg text-sm focus:outline-none focus:border-primary-orange"
          >
            {languages.map(({ code, name, native }) => (
              <option key={code} value={code}>
                {native} ({name})
              </option>
            ))}
          </select>
        </div>

        {/* Profile Card */}
        <div className="bg-bg-cream rounded-xl p-4 mb-6">
          <div className="flex items-center gap-3 mb-3">
            <div className="w-10 h-10 bg-primary-orange/20 rounded-full flex items-center justify-center">
              <User size={20} className="text-primary-orange" />
            </div>
            <div>
              <p className="text-sm font-medium text-text-dark">Guest User</p>
              <p className="text-xs text-text-muted">Sign in for personalized experience</p>
            </div>
          </div>
          <Link
            to="/profile"
            className="text-primary-orange text-sm font-medium hover:underline"
          >
            Edit Profile
          </Link>
        </div>

        {/* Quick Links */}
        <div className="mb-6">
          <h3 className="text-sm font-medium text-text-dark mb-3">Quick Links</h3>
          <div className="space-y-2">
            {quickLinks.map(({ label, path, icon: Icon }) => (
              <Link
                key={path}
                to={path}
                className="flex items-center justify-between px-3 py-2 rounded-lg text-sm text-text-muted hover:bg-gray-50 transition-colors"
              >
                <span>{label}</span>
                <Icon size={14} />
              </Link>
            ))}
          </div>
        </div>

        {/* Spacer */}
        <div className="flex-1" />

        {/* Backend Status */}
        <div className="pt-4 border-t border-border-light">
          <div className="flex items-center gap-2">
            <div className="w-2 h-2 rounded-full bg-success animate-pulse" />
            <span className="text-xs text-text-muted">Backend Connected</span>
          </div>
        </div>
      </div>
    </aside>
  )
}

export default Sidebar
