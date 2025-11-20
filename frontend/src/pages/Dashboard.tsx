/**
 * Dashboard page with invoice list, filters, and actions.
 * Apolis design system with gold branding.
 */
import React, { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { invoicesApi, queueApi, authApi } from '../lib/api'
import { getCurrentUser } from '../lib/auth'
import logo from '../assets/apolisrises_logo.jpeg'
import UploadDialog from '../components/UploadDialog'

export default function Dashboard() {
  const [invoices, setInvoices] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const [statusFilter, setStatusFilter] = useState<string>('')
  const [error, setError] = useState('')
  const [uploadDialogOpen, setUploadDialogOpen] = useState(false)
  const navigate = useNavigate()
  const user = getCurrentUser()

  useEffect(() => {
    fetchInvoices()
  }, [statusFilter])

  const fetchInvoices = async () => {
    try {
      setLoading(true)
      const data = await invoicesApi.list({ status: statusFilter || undefined })
      setInvoices(data)
    } catch (err: any) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  const handleGetNext = async () => {
    try {
      const response = await queueApi.getNext(user?.role || 'accuracy')
      if (response.invoice_id) {
        navigate(`/invoices/${response.invoice_id}`)
      }
    } catch (err: any) {
      alert(err.message || 'No invoices available')
    }
  }

  const handleLogout = () => {
    authApi.logout()
  }

  const getStatusBadge = (status: string) => {
    const badges: Record<string, string> = {
      'RECEIVED': 'bg-blue-100 text-blue-800',
      'OCR_DONE': 'bg-purple-100 text-purple-800',
      'EXTRACTED': 'bg-indigo-100 text-indigo-800',
      'PENDING_ACCURACY': 'bg-yellow-100 text-yellow-800',
      'PENDING_COMPLIANCE': 'bg-orange-100 text-orange-800',
      'VALIDATED': 'bg-green-100 text-green-800',
      'VALIDATION_FAILED': 'bg-red-100 text-red-800',
      'APPROVED': 'bg-green-100 text-green-800',
      'REJECTED': 'bg-red-100 text-red-800',
      'ESCALATED': 'bg-purple-100 text-purple-800',
    }
    return badges[status] || 'bg-gray-100 text-gray-800'
  }

  const statuses = ['RECEIVED', 'OCR_DONE', 'EXTRACTED', 'PENDING_ACCURACY', 'PENDING_COMPLIANCE', 'APPROVED', 'REJECTED']

  return (
    <div className="min-h-screen bg-gradient-to-br from-gray-50 to-gray-100">
      {/* Header with Apolis design */}
      <header className="bg-white border-b border-gray-200 shadow-sm">
        <div className="max-w-7xl mx-auto px-6 py-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <img src={logo} alt="Apolis Logo" className="w-10 h-10 rounded-lg" />
              <div>
                <h1 className="text-xl font-bold gradient-text">Invoice Agent</h1>
                <p className="text-xs text-gray-500">Agentic Invoice Processing</p>
              </div>
            </div>
            
            <div className="flex items-center gap-4">
              <div className="text-right">
                <p className="text-sm font-medium text-gray-900">{user?.name}</p>
                <p className="text-xs text-gray-500">{user?.role}</p>
              </div>
              <button
                onClick={handleLogout}
                className="px-4 py-2 text-sm text-gray-700 hover:text-gray-900 hover:bg-gray-100 rounded-lg transition-all"
              >
                Logout
              </button>
            </div>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-6 py-8">
        {/* Actions Bar */}
        <div className="mb-6 flex gap-4">
          <button
            onClick={handleGetNext}
            className="bg-gradient-to-r from-primary-600 to-primary-500 text-white px-6 py-3 rounded-lg shadow-md hover:shadow-lg hover:scale-105 transition-all duration-200 font-semibold"
          >
            🎯 Get Next Invoice
          </button>
          
          <button 
            onClick={() => setUploadDialogOpen(true)}
            className="bg-white border border-gray-300 px-6 py-3 rounded-lg shadow-sm hover:shadow-md hover:bg-gray-50 transition-all duration-200 font-medium"
          >
            📤 Upload Invoice
          </button>
        </div>

        {/* Status Filters */}
        <div className="mb-6 bg-white rounded-lg shadow-md border border-gray-200 p-4">
          <p className="text-sm font-medium text-gray-700 mb-3">Filter by Status:</p>
          <div className="flex flex-wrap gap-2">
            <button
              onClick={() => setStatusFilter('')}
              className={`px-4 py-2 rounded-lg text-sm font-medium transition-all ${
                statusFilter === '' 
                  ? 'bg-gradient-to-r from-primary-600 to-primary-500 text-white shadow-md' 
                  : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
              }`}
            >
              All
            </button>
            {statuses.map(status => (
              <button
                key={status}
                onClick={() => setStatusFilter(status)}
                className={`px-4 py-2 rounded-lg text-sm font-medium transition-all ${
                  statusFilter === status 
                    ? 'bg-gradient-to-r from-primary-600 to-primary-500 text-white shadow-md' 
                    : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
                }`}
              >
                {status.replace(/_/g, ' ')}
              </button>
            ))}
          </div>
        </div>

        {/* Invoice List */}
        <div className="bg-white rounded-lg shadow-md border border-gray-200 overflow-hidden">
          <div className="px-6 py-4 border-b border-gray-200 bg-gradient-to-r from-gray-50 to-white">
            <h2 className="text-lg font-semibold text-gray-900">
              Invoices {statusFilter && `- ${statusFilter.replace(/_/g, ' ')}`}
            </h2>
            <p className="text-sm text-gray-500">{invoices.length} invoice(s) found</p>
          </div>

          {loading ? (
            <div className="p-12 text-center">
              <div className="inline-block animate-spin h-8 w-8 border-4 border-primary-600 border-t-transparent rounded-full"></div>
              <p className="mt-4 text-gray-500">Loading invoices...</p>
            </div>
          ) : error ? (
            <div className="p-6 text-center text-red-600">
              Error: {error}
            </div>
          ) : invoices.length === 0 ? (
            <div className="p-12 text-center text-gray-500">
              No invoices found. Upload an invoice to get started!
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead className="bg-gray-50 border-b border-gray-200">
                  <tr>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">ID</th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Source</th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Status</th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Confidence</th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Created</th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-200">
                  {invoices.map((invoice: any, index: number) => (
                    <tr 
                      key={invoice.id}
                      className="hover:bg-gray-50 transition-colors animate-fade-in"
                      style={{ animationDelay: `${index * 50}ms` }}
                    >
                      <td className="px-6 py-4 whitespace-nowrap text-sm font-mono text-gray-600">
                        {invoice.id.slice(0, 8)}...
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">
                        {invoice.source}
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap">
                        <span className={`px-3 py-1 rounded-full text-xs font-medium ${getStatusBadge(invoice.status)}`}>
                          {invoice.status}
                        </span>
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-600">
                        {invoice.ocr_confidence ? `${Math.round(invoice.ocr_confidence * 100)}%` : '-'}
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-600">
                        {new Date(invoice.created_at).toLocaleString()}
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap text-sm">
                        <button
                          onClick={() => navigate(`/invoices/${invoice.id}`)}
                          className="text-primary-600 hover:text-primary-700 font-medium hover:underline"
                        >
                          View →
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Stats Cards */}
        <div className="mt-8 grid grid-cols-1 md:grid-cols-4 gap-4">
          <div className="bg-white rounded-lg shadow-md border border-gray-200 p-6">
            <p className="text-sm text-gray-500">Total Invoices</p>
            <p className="text-3xl font-bold text-gray-900 mt-2">{invoices.length}</p>
          </div>
          <div className="bg-white rounded-lg shadow-md border border-gray-200 p-6">
            <p className="text-sm text-gray-500">Pending Review</p>
            <p className="text-3xl font-bold text-yellow-600 mt-2">
              {invoices.filter(i => i.status.includes('PENDING')).length}
            </p>
          </div>
          <div className="bg-white rounded-lg shadow-md border border-gray-200 p-6">
            <p className="text-sm text-gray-500">Approved</p>
            <p className="text-3xl font-bold text-green-600 mt-2">
              {invoices.filter(i => i.status === 'APPROVED').length}
            </p>
          </div>
          <div className="bg-white rounded-lg shadow-md border border-gray-200 p-6">
            <p className="text-sm text-gray-500">Rejected</p>
            <p className="text-3xl font-bold text-red-600 mt-2">
              {invoices.filter(i => i.status === 'REJECTED').length}
            </p>
          </div>
        </div>
      </main>

      {/* Upload Dialog */}
      <UploadDialog
        isOpen={uploadDialogOpen}
        onClose={() => setUploadDialogOpen(false)}
        onSuccess={() => {
          fetchInvoices()
          alert('Invoice uploaded successfully!')
        }}
      />
    </div>
  )
}
