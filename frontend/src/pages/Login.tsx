/**
 * Login page with Apolis design system.
 */
import React, { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { authApi } from '../lib/api'
import { setToken, setCurrentUser } from '../lib/auth'
import logo from '../assets/apolisrises_logo.jpeg'

export default function Login() {
  const [email, setEmail] = useState('admin@test.com')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const navigate = useNavigate()

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setLoading(true)

    try {
      const response = await authApi.login(email, password)
      
      // DEBUG: Log the response
      console.log('Login response:', response)
      console.log('access_token:', response.access_token)
      console.log('user:', response.user)
      
      // Store token and user info
      setToken(response.access_token)
      setCurrentUser(response.user)
      
      // Redirect to dashboard
      navigate('/dashboard')
    } catch (err: any) {
      setError(err.message || 'Login failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-gray-50 to-gray-100 animate-fade-in">
      <div className="max-w-md w-full mx-4">
        {/* Card with Apolis styling */}
        <div className="bg-white rounded-lg shadow-md border border-gray-200 overflow-hidden">
          {/* Header with gradient */}
          <div className="bg-gradient-to-r from-primary-600 to-primary-500 px-8 py-6">
            <div className="flex items-center justify-center gap-3">
              <img 
                src={logo} 
                alt="Apolis Logo" 
                className="w-12 h-12 object-contain rounded-lg shadow-md"
              />
              <h1 className="text-2xl font-bold text-white">
                Invoice Agent
              </h1>
            </div>
            <p className="text-center text-primary-50 text-sm mt-2">
              Agentic Invoice Processing System
            </p>
          </div>

          {/* Form */}
          <div className="px-8 py-6">
            <form onSubmit={handleSubmit} className="space-y-5">
              {error && (
                <div className="bg-red-100 border border-red-200 text-red-800 px-4 py-3 rounded-lg text-sm animate-slide-in">
                  {error}
                </div>
              )}

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">
                  Email Address
                </label>
                <input
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="w-full px-4 py-2.5 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500 focus:border-primary-500 outline-none transition-all"
                  placeholder="admin@test.com"
                  required
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">
                  Password
                </label>
                <input
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full px-4 py-2.5 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500 focus:border-primary-500 outline-none transition-all"
                  placeholder="••••••••"
                  required
                />
              </div>

              <button
                type="submit"
                disabled={loading}
                className="w-full bg-gradient-to-r from-primary-600 to-primary-500 text-white font-semibold py-3 rounded-lg shadow-md hover:shadow-lg hover:scale-[1.02] transition-all duration-200 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                {loading ? (
                  <span className="flex items-center justify-center gap-2">
                    <svg className="animate-spin h-5 w-5" viewBox="0 0 24 24">
                      <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" fill="none" />
                      <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
                    </svg>
                    Signing in...
                  </span>
                ) : (
                  'Sign In'
                )}
              </button>
            </form>

            {/* Test credentials hint */}
            <div className="mt-6 p-4 bg-gray-50 rounded-lg border border-gray-200">
              <p className="text-xs font-medium text-gray-600 mb-2">Test Credentials:</p>
              <p className="text-xs text-gray-500 font-mono">
                admin@test.com / test123
              </p>
              <p className="text-xs text-gray-400 mt-1">
                (Other roles: accuracy@test.com, compliance@test.com, senior@test.com)
              </p>
            </div>
          </div>
        </div>

        {/* Footer */}
        <p className="text-center text-sm text-gray-500 mt-6">
          Powered by Apolis · v1.0.0
        </p>
      </div>
    </div>
  )
}
