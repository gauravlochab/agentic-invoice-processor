/**
 * React application entry point with routing.
 */
import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import './index.css'

// Import pages
import Login from './pages/Login'
import Inbox from './pages/Inbox'
import Chat from './pages/Chat'
import InvoiceDetail from './pages/InvoiceDetail'
import { AccuracyReviewScreen } from './pages/AccuracyReviewScreen'
import { ComplianceReviewScreen } from './pages/ComplianceReviewScreen'

// Import auth utilities
import { isAuthenticated } from './lib/auth'

// Protected Route wrapper
function ProtectedRoute({ children }: { children: React.ReactNode }) {
  return isAuthenticated() ? <>{children}</> : <Navigate to="/login" replace />
}

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route
          path="/inbox"
          element={
            <ProtectedRoute>
              <Inbox />
            </ProtectedRoute>
          }
        />
        <Route
          path="/chat"
          element={
            <ProtectedRoute>
              <Chat />
            </ProtectedRoute>
          }
        />
        <Route
          path="/invoices/:id"
          element={
            <ProtectedRoute>
              <InvoiceDetail />
            </ProtectedRoute>
          }
        />
        <Route
          path="/invoices/:id/accuracy-review"
          element={
            <ProtectedRoute>
              <AccuracyReviewScreen />
            </ProtectedRoute>
          }
        />
        <Route
          path="/invoices/:id/compliance-review"
          element={
            <ProtectedRoute>
              <ComplianceReviewScreen />
            </ProtectedRoute>
          }
        />
        {/* Redirect old dashboard route to inbox */}
        <Route path="/dashboard" element={<Navigate to="/inbox" replace />} />
        {/* Default redirect */}
        <Route path="/" element={isAuthenticated() ? <Navigate to="/inbox" replace /> : <Navigate to="/login" replace />} />
      </Routes>
    </BrowserRouter>
  )
}

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
)
