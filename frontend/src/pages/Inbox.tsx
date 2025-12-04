/**
 * Inbox page - Invoice list with filters and actions.
 * Premium UI/UX Enhancement with glassmorphism, animations, and modern design
 */
import React, { useState, useEffect, useCallback } from 'react'
import { useNavigate } from 'react-router-dom'
import { invoicesApi, queueApi, emailSyncApi, EmailSyncStatus } from '../lib/api'
import { getCurrentUser } from '../lib/auth'
import Navigation from '../components/Navigation'
import UploadDialog from '../components/UploadDialog'
import FilterSidebar, { FilterState } from '../components/FilterSidebar'
import { PremiumCard } from '../components/PremiumCard'
import { StatusBadge } from '../components/AnimatedBadge'

export default function Inbox() {
  const [invoices, setInvoices] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [uploadDialogOpen, setUploadDialogOpen] = useState(false)
  const [vendors, setVendors] = useState<string[]>([])
  const [filters, setFilters] = useState<FilterState>({
    status: [],
    dateFrom: '',
    dateTo: '',
    vendors: [],
    searchVendor: ''
  })
  
  // Email sync state
  const [emailSyncStatus, setEmailSyncStatus] = useState<EmailSyncStatus[]>([])
  const [syncLoading, setSyncLoading] = useState(false)
  const [showSyncPanel, setShowSyncPanel] = useState(false)
  
  const navigate = useNavigate()
  const user = getCurrentUser()

  // Fetch vendors for filter and email sync status
  useEffect(() => {
    fetchVendors()
    fetchEmailSyncStatus()
    // Refresh sync status every 30 seconds
    const interval = setInterval(fetchEmailSyncStatus, 30000)
    return () => clearInterval(interval)
  }, [])

  // Fetch invoices when filters change
  useEffect(() => {
    fetchInvoices()
  }, [filters])

  const fetchEmailSyncStatus = async () => {
    try {
      const status = await emailSyncApi.getStatus()
      setEmailSyncStatus(status)
    } catch (err: any) {
      console.error('Failed to fetch email sync status:', err)
    }
  }

  const handleManualSync = async () => {
    try {
      setSyncLoading(true)
      const result = await emailSyncApi.triggerSync()
      if (result.success) {
        // Refresh invoices and sync status after successful sync
        await fetchInvoices()
        await fetchEmailSyncStatus()
      }
    } catch (err: any) {
      console.error('Manual sync failed:', err)
    } finally {
      setSyncLoading(false)
    }
  }

  const fetchVendors = async () => {
    try {
      const data = await invoicesApi.getVendors()
      setVendors(data.vendors || [])
    } catch (err: any) {
      console.error('Failed to fetch vendors:', err)
    }
  }

  const fetchInvoices = async () => {
    try {
      setLoading(true)
      setError('')
      
      const params: any = {}
      
      // Apply filters
      if (filters.status.length > 0) {
        params.status = filters.status
      }
      if (filters.dateFrom) {
        params.dateFrom = filters.dateFrom
      }
      if (filters.dateTo) {
        params.dateTo = filters.dateTo
      }
      if (filters.vendors.length > 0) {
        params.vendors = filters.vendors
      }
      
      const data = await invoicesApi.list(params)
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

  const handleFilterChange = useCallback((newFilters: FilterState) => {
    setFilters(newFilters)
  }, [])

  const formatCurrency = (amount: number | null | undefined, currency: string = 'INR') => {
    if (amount === null || amount === undefined) return 'N/A'
    
    // Currency symbol mapping
    const currencySymbols: Record<string, string> = {
      'INR': '₹',
      'USD': '$',
      'EUR': '€',
      'GBP': '£',
      'JPY': '¥',
      'AUD': 'A$',
      'CAD': 'C$',
    }
    
    const symbol = currencySymbols[currency] || currency
    
    // Use appropriate locale for currency formatting
    // USD, EUR, GBP use Western format (1,000,000.00)
    // INR uses Indian format (10,00,000.00 - lakhs/crores)
    const locale = currency === 'INR' ? 'en-IN' : 'en-US'
    const formatted = amount.toLocaleString(locale, { 
      minimumFractionDigits: currency === 'JPY' ? 0 : 2,
      maximumFractionDigits: currency === 'JPY' ? 0 : 2
    })
    
    return `${symbol}${formatted}`
  }

  const formatDate = (dateString: string | null | undefined) => {
    if (!dateString) return 'N/A'
    try {
      const date = new Date(dateString)
      return date.toLocaleDateString('en-IN', { year: 'numeric', month: 'short', day: 'numeric' })
    } catch {
      return dateString
    }
  }

  // Generate consistent brand gold color for all vendor avatars
  const getVendorColor = (vendorName: string) => {
    // Always return the same brand gold color
    return 'from-primary-400 to-primary-600'
  }


  // Calculate stats
  const stats = {
    total: invoices.length,
    pending: invoices.filter(i => i.status && i.status.includes('PENDING')).length,
    approved: invoices.filter(i => i.status === 'APPROVED').length,
    rejected: invoices.filter(i => i.status === 'REJECTED').length
  }

  // Calculate status counts for filter
  const statusCounts: Record<string, number> = {}
  invoices.forEach(inv => {
    if (inv.status) {
      statusCounts[inv.status] = (statusCounts[inv.status] || 0) + 1
    }
  })

  return (
    <div className="min-h-screen bg-gradient-to-br from-neutral-50 via-primary-50/30 to-neutral-100">
      <Navigation />

      <main className="w-full px-8 py-8">
        {/* Action Buttons */}
        <div className="mb-6 flex gap-4 items-center">
          <button
            onClick={handleGetNext}
            className="btn-primary"
          >
            <span className="text-xl mr-2">🎯</span> Get Next Invoice
          </button>
          
          <button 
            onClick={() => setUploadDialogOpen(true)}
            className="btn-ghost"
          >
            <span className="text-xl mr-2">📤</span> Upload Invoice
          </button>
          
          {/* Email Sync Button & Status */}
          <div className="ml-auto flex items-center gap-3">
            {emailSyncStatus.length > 0 && (
              <div className="flex items-center gap-2 text-sm">
                {emailSyncStatus.map(status => (
                  <div 
                    key={status.provider}
                    className={`flex items-center gap-1.5 px-3 py-1.5 rounded-full ${
                      status.is_running 
                        ? 'bg-success-100 text-success-700' 
                        : status.error_message 
                          ? 'bg-error-100 text-error-700'
                          : 'bg-neutral-100 text-neutral-600'
                    }`}
                    title={status.error_message || `Last sync: ${status.last_sync_time ? new Date(status.last_sync_time).toLocaleString() : 'Never'}`}
                  >
                    <span className={`w-2 h-2 rounded-full ${
                      status.is_running ? 'bg-success-500 animate-pulse' : 
                      status.error_message ? 'bg-error-500' : 'bg-neutral-400'
                    }`} />
                    <span className="font-medium capitalize">{status.provider}</span>
                    {status.is_running && (
                      <span className="text-xs">({status.emails_processed_today} today)</span>
                    )}
                  </div>
                ))}
              </div>
            )}
            
            <button
              onClick={handleManualSync}
              disabled={syncLoading}
              className="btn-ghost flex items-center gap-2"
              title="Manually trigger email sync"
            >
              {syncLoading ? (
                <span className="inline-block animate-spin h-4 w-4 border-2 border-primary-500 border-t-transparent rounded-full" />
              ) : (
                <span className="text-xl">📧</span>
              )}
              <span>{syncLoading ? 'Syncing...' : 'Sync Email'}</span>
            </button>
          </div>
        </div>

        {/* Premium Stats Cards */}
        <div className="mb-8 grid grid-cols-1 md:grid-cols-4 gap-4 animate-slide-up">
          <PremiumCard className="stat-card p-4">
            <div>
              <p className="text-xs font-medium text-neutral-500 mb-1">Total Invoices</p>
              <p className="text-3xl font-bold text-neutral-900 mt-2">{stats.total}</p>
            </div>
          </PremiumCard>

          <PremiumCard className="stat-card p-4">
            <div>
              <p className="text-xs font-medium text-neutral-500 mb-1">Pending Review</p>
              <p className="text-3xl font-bold text-warning-600 mt-2">{stats.pending}</p>
            </div>
          </PremiumCard>

          <PremiumCard className="stat-card p-4">
            <div>
              <p className="text-xs font-medium text-neutral-500 mb-1">Approved</p>
              <p className="text-3xl font-bold text-success-600 mt-2">{stats.approved}</p>
            </div>
          </PremiumCard>

          <PremiumCard className="stat-card p-4">
            <div>
              <p className="text-xs font-medium text-neutral-500 mb-1">Rejected</p>
              <p className="text-3xl font-bold text-error-600 mt-2">{stats.rejected}</p>
            </div>
          </PremiumCard>
        </div>

        {/* Main Content: Two-Column Layout */}
        <div className="flex gap-6">
          {/* Left Sidebar - Filters */}
          <FilterSidebar
            onFilterChange={handleFilterChange}
            vendors={vendors}
            statusCounts={statusCounts}
          />

          {/* Right Content - Invoice Cards */}
          <div className="flex-1">
            <PremiumCard variant="glass" className="p-6 mb-4">
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="text-xl font-bold text-neutral-900">Invoices</h2>
                  <p className="text-sm text-neutral-500 mt-1">
                    {invoices.length} invoice{invoices.length !== 1 ? 's' : ''} found
                  </p>
                </div>
              </div>
            </PremiumCard>

            {loading ? (
              <PremiumCard className="p-12 text-center">
                <div className="inline-block animate-spin h-10 w-10 border-4 border-primary-500 border-t-transparent rounded-full"></div>
                <p className="mt-4 text-neutral-600 font-medium">Loading invoices...</p>
              </PremiumCard>
            ) : error ? (
              <PremiumCard className="p-8 text-center">
                <div className="text-5xl mb-4">⚠️</div>
                <p className="text-error-600 font-semibold">Error: {error}</p>
              </PremiumCard>
            ) : invoices.length === 0 ? (
              <PremiumCard className="p-12 text-center">
                <div className="text-6xl mb-4">📭</div>
                <p className="text-neutral-500 text-lg">No invoices found.</p>
                <p className="text-neutral-400 text-sm mt-2">Try adjusting your filters or upload a new invoice!</p>
              </PremiumCard>
            ) : (
              <div className="space-y-3">
                {invoices.map((invoice: any, index: number) => (
                  <PremiumCard
                    key={invoice.id}
                    className="p-4 cursor-pointer animate-slide-up"
                    style={{ animationDelay: `${index * 50}ms` } as React.CSSProperties}
                    onClick={() => navigate(`/invoices/${invoice.id}`)}
                  >
                    <div className="flex items-center gap-4">
                      {/* Vendor Avatar */}
                      <div
                        className={`w-10 h-10 rounded-xl bg-gradient-to-br ${getVendorColor(
                          invoice.vendor_name
                        )} flex items-center justify-center text-white font-bold text-lg shadow-md flex-shrink-0`}
                      >
                        {(invoice.vendor_name || 'U')[0].toUpperCase()}
                      </div>

                      {/* Vendor Info */}
                      <div className="flex-1 min-w-0">
                        <h3 className="text-base font-bold text-neutral-900 truncate">
                          {invoice.vendor_name || 'Unknown Vendor'}
                        </h3>
                        {invoice.invoice_number && (
                          <p className="text-xs text-neutral-500">
                            Invoice #{invoice.invoice_number}
                          </p>
                        )}
                      </div>

                      {/* Purpose - AI Generated Summary */}
                      <div 
                        className="flex items-center gap-1.5 flex-shrink-0 min-w-[120px]" 
                        title={invoice.purpose || 'No description'}
                        onClick={(e) => {
                          e.stopPropagation()
                          console.log('🔍 Invoice purpose:', invoice.purpose)
                          console.log('🔍 Invoice purpose_summary:', invoice.purpose_summary)
                        }}
                      >
                        <span className="text-base">📋</span>
                        <span className="text-xs font-medium text-neutral-600">
                          {invoice.purpose_summary || 'General'}
                        </span>
                      </div>

                      {/* Dates - Fixed width */}
                      <div className="text-xs text-neutral-600 space-y-1 w-40 flex-shrink-0">
                        <div>
                          <span className="text-neutral-400">Date:</span>{' '}
                          <span className="font-medium">{formatDate(invoice.invoice_date)}</span>
                        </div>
                        <div>
                          <span className="text-neutral-400">Due:</span>{' '}
                          <span className="font-medium">{formatDate(invoice.due_date)}</span>
                        </div>
                      </div>

                      {/* Amount - Fixed width for alignment */}
                      <div className="text-right w-36 flex-shrink-0">
                        <div className="text-xl font-bold gradient-text">
                          {formatCurrency(invoice.total, invoice.currency)}
                        </div>
                      </div>

                      {/* Status Badge - Fixed width */}
                      <div className="w-40 flex-shrink-0">
                        <StatusBadge status={invoice.status || 'pending'} />
                      </div>

                      {/* Action Button */}
                      <button
                        onClick={(e) => {
                          e.stopPropagation()
                          navigate(`/invoices/${invoice.id}`)
                        }}
                        className="btn-icon-primary flex-shrink-0"
                        title="View invoice details"
                      >
                        <svg
                          className="w-5 h-5"
                          fill="none"
                          stroke="currentColor"
                          viewBox="0 0 24 24"
                        >
                          <path
                            strokeLinecap="round"
                            strokeLinejoin="round"
                            strokeWidth={2}
                            d="M9 5l7 7-7 7"
                          />
                        </svg>
                      </button>
                    </div>
                  </PremiumCard>
                ))}
              </div>
            )}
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
