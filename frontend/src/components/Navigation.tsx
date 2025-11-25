/**
 * Navigation component - Premium UI/UX Enhancement
 * Glassmorphic navbar with smooth animations and modern design
 */
import React, { useState, useEffect } from 'react'
import { useNavigate, useLocation } from 'react-router-dom'
import { getCurrentUser } from '../lib/auth'
import { authApi } from '../lib/api'
import logo from '../assets/apolisrises_logo.jpeg'
import { ContractUploadDialog } from './ContractUploadDialog'

export default function Navigation() {
  const navigate = useNavigate()
  const location = useLocation()
  const user = getCurrentUser()
  const [scrolled, setScrolled] = useState(false)
  const [userMenuOpen, setUserMenuOpen] = useState(false)
  const [contractUploadOpen, setContractUploadOpen] = useState(false)

  // Handle scroll to add shadow
  useEffect(() => {
    const handleScroll = () => {
      setScrolled(window.scrollY > 10)
    }
    window.addEventListener('scroll', handleScroll)
    return () => window.removeEventListener('scroll', handleScroll)
  }, [])

  const handleLogout = () => {
    authApi.logout()
    navigate('/login')
  }

  const tabs = [
    { name: 'Inbox', path: '/inbox', icon: '📥' },
    { name: 'Chat', path: '/chat', icon: '💬' }
  ]

  const isActive = (path: string) => location.pathname === path

  return (
    <header 
      className={`glass-strong border-b border-neutral-200/50 sticky top-0 z-50 transition-all duration-300 ${
        scrolled ? 'shadow-elevation-2' : 'shadow-soft'
      }`}
    >
      <div className="w-full px-8">
        <div className="flex items-center justify-between py-4">
          {/* Logo and Title */}
          <div className="flex items-center gap-3 group cursor-pointer" onClick={() => navigate('/inbox')}>
            <div className="relative">
              <div className="absolute inset-0 bg-gradient-to-br from-primary-400 to-primary-600 rounded-lg blur-sm opacity-0 group-hover:opacity-30 transition-opacity duration-300"></div>
              <img 
                src={logo} 
                alt="Apolis Logo" 
                className="relative w-10 h-10 rounded-lg shadow-md group-hover:scale-105 transition-transform duration-300" 
              />
            </div>
            <div>
              <h1 className="text-xl font-bold gradient-text">Invoice Agent</h1>
              <p className="text-xs text-neutral-500 font-medium">Agentic Invoice Processing</p>
            </div>
          </div>

          {/* User Info and Logout */}
          <div className="flex items-center gap-4">
            {/* Contract Upload Button */}
            <button
              onClick={() => setContractUploadOpen(true)}
              className="flex items-center gap-2 px-4 py-2 bg-gradient-to-r from-primary-600 to-primary-500 text-white rounded-lg hover:from-primary-700 hover:to-primary-600 shadow-md hover:shadow-lg transition-all font-medium"
            >
              <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
              </svg>
              <span className="hidden sm:inline">Upload Contract</span>
            </button>

            <div className="relative">
              <button
                onClick={() => setUserMenuOpen(!userMenuOpen)}
                className="flex items-center gap-3 px-4 py-2 rounded-lg hover:bg-neutral-100/80 transition-all group"
              >
                {/* User Avatar */}
                <div className="w-9 h-9 rounded-lg bg-primary-500 flex items-center justify-center text-neutral-900 font-bold shadow-md group-hover:shadow-md transition-all">
                  {user?.name?.[0]?.toUpperCase() || 'U'}
                </div>
                {/* User Info */}
                <div className="text-right hidden md:block">
                  <p className="text-sm font-semibold text-neutral-900">{user?.name}</p>
                  <p className="text-xs text-neutral-500 capitalize">{user?.role}</p>
                </div>
                {/* Dropdown Arrow */}
                <svg 
                  className={`w-4 h-4 text-neutral-400 transition-transform duration-200 ${userMenuOpen ? 'rotate-180' : ''}`} 
                  fill="none" 
                  stroke="currentColor" 
                  viewBox="0 0 24 24"
                >
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
                </svg>
              </button>

              {/* Dropdown Menu */}
              {userMenuOpen && (
                <div className="absolute right-0 mt-2 w-56 glass-strong border border-neutral-200 rounded-xl shadow-elevation-3 overflow-hidden animate-slide-in">
                  <div className="p-4 border-b border-neutral-200/50 bg-primary-50/50">
                    <p className="text-sm font-semibold text-neutral-900">{user?.name}</p>
                    <p className="text-xs text-neutral-600 mt-1">{user?.email || 'user@example.com'}</p>
                    <span className="inline-block mt-2 px-2 py-1 text-xs font-medium bg-primary-100 text-primary-700 rounded-full capitalize">
                      {user?.role}
                    </span>
                  </div>
                  <div className="p-2">
                    <button
                      onClick={() => {
                        setUserMenuOpen(false)
                        // Navigate to profile if exists
                      }}
                      className="w-full flex items-center gap-3 px-3 py-2 text-sm text-neutral-700 hover:bg-neutral-100 rounded-lg transition-colors"
                    >
                      <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" />
                      </svg>
                      Profile Settings
                    </button>
                    <button
                      onClick={() => {
                        setUserMenuOpen(false)
                        handleLogout()
                      }}
                      className="w-full flex items-center gap-3 px-3 py-2 text-sm text-error-600 hover:bg-error-50 rounded-lg transition-colors"
                    >
                      <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17 16l4-4m0 0l-4-4m4 4H7m6 4v1a3 3 0 01-3 3H6a3 3 0 01-3-3V7a3 3 0 013-3h4a3 3 0 013 3v1" />
                      </svg>
                      Logout
                    </button>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Premium Tab Navigation */}
        <div className="flex gap-1 -mb-px">
          {tabs.map((tab) => (
            <button
              key={tab.path}
              onClick={() => navigate(tab.path)}
              className={`nav-link ${isActive(tab.path) ? 'nav-link-active' : ''} px-6 py-3 font-medium text-sm rounded-t-lg transition-all`}
            >
              <span className="text-lg mr-2">{tab.icon}</span>
              {tab.name}
            </button>
          ))}
        </div>
      </div>

      {/* Click outside to close dropdown */}
      {userMenuOpen && (
        <div 
          className="fixed inset-0 z-40" 
          onClick={() => setUserMenuOpen(false)}
        />
      )}

      {/* Contract Upload Dialog */}
      <ContractUploadDialog
        isOpen={contractUploadOpen}
        onClose={() => setContractUploadOpen(false)}
        onSuccess={() => {
          alert('Contract uploaded successfully!')
        }}
      />
    </header>
  )
}
