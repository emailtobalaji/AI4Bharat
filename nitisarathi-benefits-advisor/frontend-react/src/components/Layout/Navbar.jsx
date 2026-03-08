import { useState } from 'react'
import { NavLink } from 'react-router-dom'
import { MessageSquare, Grid, Bookmark, User, LogOut, ChevronDown } from 'lucide-react'
import { useAuth } from '../../contexts/AuthContext'
import LoginModal from '../Auth/LoginModal'

const navItems = [
  { path: '/', label: 'Chat', icon: MessageSquare },
  { path: '/browse', label: 'Browse Schemes', icon: Grid },
  { path: '/saved', label: 'Saved', icon: Bookmark },
  { path: '/profile', label: 'My Profile', icon: User }
]

function Navbar() {
  const { user, isAuthenticated, logout, loading } = useAuth()
  const [showLoginModal, setShowLoginModal] = useState(false)
  const [authMode, setAuthMode] = useState('login')
  const [showUserMenu, setShowUserMenu] = useState(false)

  const handleLoginClick = () => {
    setAuthMode('login')
    setShowLoginModal(true)
  }

  const handleSignupClick = () => {
    setAuthMode('signup')
    setShowLoginModal(true)
  }

  const handleLogout = async () => {
    await logout()
    setShowUserMenu(false)
  }

  return (
    <>
      <nav className="bg-white shadow-navbar sticky top-0 z-50">
        <div className="px-6 h-16 flex items-center justify-between">
          {/* Logo */}
          <div
            className="flex items-center gap-3 cursor-pointer"
            onClick={() => window.location.reload()}
          >
            <div className="w-10 h-10 bg-primary-orange rounded-full flex items-center justify-center">
              <span className="text-white font-bold text-lg">N</span>
            </div>
            <span className="text-xl font-semibold text-text-dark">NitiSarathi</span>
          </div>

          {/* Navigation Tabs */}
          <div className="flex items-center gap-1">
            {navItems.map(({ path, label, icon: Icon }) => (
              <NavLink
                key={path}
                to={path}
                className={({ isActive }) =>
                  `flex items-center gap-2 px-4 py-2 rounded-lg transition-colors duration-200 ${
                    isActive
                      ? 'bg-primary-orange/10 text-primary-orange font-medium'
                      : 'text-text-muted hover:bg-gray-100'
                  }`
                }
              >
                <Icon size={18} />
                <span className="text-sm">{label}</span>
              </NavLink>
            ))}
          </div>

          {/* Auth Section */}
          <div className="flex items-center gap-3">
            {loading ? (
              <div className="w-24 h-8 bg-gray-200 animate-pulse rounded-lg" />
            ) : isAuthenticated ? (
              /* User Menu */
              <div className="relative">
                <button
                  onClick={() => setShowUserMenu(!showUserMenu)}
                  className="flex items-center gap-2 px-3 py-2 rounded-lg hover:bg-gray-100 transition-colors"
                >
                  <div className="w-8 h-8 bg-primary-orange/20 rounded-full flex items-center justify-center">
                    <span className="text-primary-orange font-medium text-sm">
                      {user?.name?.charAt(0)?.toUpperCase() || 'U'}
                    </span>
                  </div>
                  <span className="text-sm font-medium text-text-dark max-w-[120px] truncate">
                    {user?.name || 'User'}
                  </span>
                  <ChevronDown size={16} className={`text-text-muted transition-transform ${showUserMenu ? 'rotate-180' : ''}`} />
                </button>

                {/* Dropdown Menu */}
                {showUserMenu && (
                  <>
                    <div
                      className="fixed inset-0 z-10"
                      onClick={() => setShowUserMenu(false)}
                    />
                    <div className="absolute right-0 mt-2 w-48 bg-white rounded-lg shadow-lg border z-20 py-1">
                      <div className="px-4 py-2 border-b">
                        <p className="text-sm font-medium text-text-dark truncate">{user?.name}</p>
                        <p className="text-xs text-text-muted truncate">{user?.email}</p>
                      </div>
                      <NavLink
                        to="/profile"
                        className="flex items-center gap-2 px-4 py-2 text-sm text-text-dark hover:bg-gray-50"
                        onClick={() => setShowUserMenu(false)}
                      >
                        <User size={16} />
                        <span>My Profile</span>
                      </NavLink>
                      <button
                        onClick={handleLogout}
                        className="flex items-center gap-2 w-full px-4 py-2 text-sm text-red-600 hover:bg-red-50"
                      >
                        <LogOut size={16} />
                        <span>Logout</span>
                      </button>
                    </div>
                  </>
                )}
              </div>
            ) : (
              /* Auth Buttons */
              <>
                <button
                  onClick={handleLoginClick}
                  className="btn-ghost text-sm"
                >
                  Login
                </button>
                <button
                  onClick={handleSignupClick}
                  className="btn-primary text-sm"
                >
                  Sign Up
                </button>
              </>
            )}
          </div>
        </div>
      </nav>

      {/* Login Modal */}
      <LoginModal
        isOpen={showLoginModal}
        onClose={() => setShowLoginModal(false)}
        initialMode={authMode}
      />
    </>
  )
}

export default Navbar
