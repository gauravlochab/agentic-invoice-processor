/**
 * FilterSidebar Component
 * Premium UI/UX Enhancement with glassmorphism and smooth animations
 */
import React, { useState, useEffect } from 'react'
import { PremiumCard } from './PremiumCard'
import { AnimatedBadge } from './AnimatedBadge'

interface FilterSidebarProps {
  onFilterChange: (filters: FilterState) => void
  vendors: string[]
  statusCounts: Record<string, number>
}

export interface FilterState {
  status: string[]
  dateFrom: string
  dateTo: string
  vendors: string[]
  searchVendor: string
}

const STATUSES = [
  { key: 'RECEIVED', label: 'Received', variant: 'info' as const },
  { key: 'OCR_DONE', label: 'OCR Done', variant: 'info' as const },
  { key: 'EXTRACTED', label: 'Extracted', variant: 'info' as const },
  { key: 'PENDING_ACCURACY', label: 'Pending Accuracy', variant: 'warning' as const },
  { key: 'PENDING_COMPLIANCE', label: 'Pending Compliance', variant: 'warning' as const },
  { key: 'PENDING_SENIOR_REVIEW', label: 'Senior Review', variant: 'warning' as const },
  { key: 'APPROVED', label: 'Approved', variant: 'success' as const },
  { key: 'REJECTED', label: 'Rejected', variant: 'error' as const },
  { key: 'ESCALATED', label: 'Escalated (Legacy)', variant: 'error' as const },
]

export default function FilterSidebar({ onFilterChange, vendors, statusCounts }: FilterSidebarProps) {
  const [filters, setFilters] = useState<FilterState>({
    status: [],
    dateFrom: '',
    dateTo: '',
    vendors: [],
    searchVendor: ''
  })

  const [expandedSections, setExpandedSections] = useState({
    status: false,
    date: false,
    vendor: false
  })

  // Notify parent of filter changes
  useEffect(() => {
    onFilterChange(filters)
  }, [filters, onFilterChange])

  const toggleStatus = (status: string) => {
    setFilters(prev => ({
      ...prev,
      status: prev.status.includes(status)
        ? prev.status.filter(s => s !== status)
        : [...prev.status, status]
    }))
  }

  const toggleVendor = (vendor: string) => {
    setFilters(prev => ({
      ...prev,
      vendors: prev.vendors.includes(vendor)
        ? prev.vendors.filter(v => v !== vendor)
        : [...prev.vendors, vendor]
    }))
  }

  const clearAllFilters = () => {
    setFilters({
      status: [],
      dateFrom: '',
      dateTo: '',
      vendors: [],
      searchVendor: ''
    })
  }

  const toggleSection = (section: keyof typeof expandedSections) => {
    setExpandedSections(prev => ({
      ...prev,
      [section]: !prev[section]
    }))
  }

  const hasActiveFilters = 
    filters.status.length > 0 ||
    filters.dateFrom ||
    filters.dateTo ||
    filters.vendors.length > 0

  // Filter vendors by search
  const filteredVendors = vendors.filter(vendor =>
    vendor.toLowerCase().includes(filters.searchVendor.toLowerCase())
  )

  return (
    <aside className="w-72 flex-shrink-0 p-4 space-y-4 overflow-y-auto scrollbar-thin">
      {/* Header Card */}
      <PremiumCard variant="glass" className="p-4">
        <div className="flex items-center justify-between">
          <h3 className="font-bold text-lg text-neutral-900 flex items-center gap-2">
            <span className="text-xl">🔍</span> Filters
          </h3>
          {hasActiveFilters && (
            <button
              onClick={clearAllFilters}
              className="text-xs font-medium text-error-600 hover:text-error-700 px-3 py-1 rounded-lg hover:bg-error-50 transition-colors"
            >
              Clear All
            </button>
          )}
        </div>
      </PremiumCard>

      {/* Status Filter Section */}
      <PremiumCard variant="glass" className="p-4">
        <button
          onClick={() => toggleSection('status')}
          className="flex items-center justify-between w-full text-left mb-3 group"
        >
          <span className="text-sm font-semibold text-neutral-900 flex items-center gap-2">
            <span className="text-lg">📊</span> Status
          </span>
          <span className="text-neutral-400 group-hover:text-neutral-600 transition-colors">
            {expandedSections.status ? (
              <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
              </svg>
            ) : (
              <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
              </svg>
            )}
          </span>
        </button>
        
        {expandedSections.status && (
          <div className="space-y-2 animate-slide-in">
            {STATUSES.map((status, index) => (
              <label 
                key={status.key} 
                className="flex items-center justify-between cursor-pointer hover:bg-neutral-50 p-2 rounded-lg transition-all group animate-fade-in"
                style={{ animationDelay: `${index * 30}ms` } as React.CSSProperties}
              >
                <div className="flex items-center gap-2 flex-1 min-w-0">
                  <input
                    type="checkbox"
                    checked={filters.status.includes(status.key)}
                    onChange={() => toggleStatus(status.key)}
                    className="w-4 h-4 text-primary-600 rounded border-neutral-300 focus:ring-2 focus:ring-primary-400"
                  />
                  <span className="text-sm text-neutral-700 truncate">
                    {status.label}
                  </span>
                </div>
                {statusCounts[status.key] > 0 && (
                  <span className="text-xs font-medium bg-neutral-100 text-neutral-700 px-2 py-1 rounded-full ml-2">
                    {statusCounts[status.key]}
                  </span>
                )}
              </label>
            ))}
          </div>
        )}
      </PremiumCard>

      {/* Date Range Filter Section */}
      <PremiumCard variant="glass" className="p-4">
        <button
          onClick={() => toggleSection('date')}
          className="flex items-center justify-between w-full text-left mb-3 group"
        >
          <span className="text-sm font-semibold text-neutral-900 flex items-center gap-2">
            <span className="text-lg">📅</span> Date Range
          </span>
          <span className="text-neutral-400 group-hover:text-neutral-600 transition-colors">
            {expandedSections.date ? (
              <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
              </svg>
            ) : (
              <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
              </svg>
            )}
          </span>
        </button>
        
        {expandedSections.date && (
          <div className="space-y-3 animate-slide-in">
            <div>
              <label className="text-xs font-medium text-neutral-600 block mb-1.5">From Date</label>
              <input
                type="date"
                value={filters.dateFrom}
                onChange={(e) => setFilters(prev => ({ ...prev, dateFrom: e.target.value }))}
                className="input-premium w-full text-sm"
              />
            </div>
            <div>
              <label className="text-xs font-medium text-neutral-600 block mb-1.5">To Date</label>
              <input
                type="date"
                value={filters.dateTo}
                onChange={(e) => setFilters(prev => ({ ...prev, dateTo: e.target.value }))}
                className="input-premium w-full text-sm"
              />
            </div>
            {/* Quick date filters */}
            <div className="flex flex-wrap gap-2 pt-2">
              <button
                onClick={() => {
                  const today = new Date().toISOString().split('T')[0]
                  setFilters(prev => ({ ...prev, dateFrom: today, dateTo: today }))
                }}
                className="text-xs px-3 py-1.5 bg-neutral-100 hover:bg-primary-50 hover:text-primary-700 hover:border-primary-300 border border-neutral-200 rounded-full font-medium transition-all"
              >
                Today
              </button>
              <button
                onClick={() => {
                  const today = new Date()
                  const weekAgo = new Date(today.getTime() - 7 * 24 * 60 * 60 * 1000)
                  setFilters(prev => ({
                    ...prev,
                    dateFrom: weekAgo.toISOString().split('T')[0],
                    dateTo: today.toISOString().split('T')[0]
                  }))
                }}
                className="text-xs px-3 py-1.5 bg-neutral-100 hover:bg-primary-50 hover:text-primary-700 hover:border-primary-300 border border-neutral-200 rounded-full font-medium transition-all"
              >
                Last 7 Days
              </button>
              <button
                onClick={() => {
                  const today = new Date()
                  const monthAgo = new Date(today.getFullYear(), today.getMonth() - 1, today.getDate())
                  setFilters(prev => ({
                    ...prev,
                    dateFrom: monthAgo.toISOString().split('T')[0],
                    dateTo: today.toISOString().split('T')[0]
                  }))
                }}
                className="text-xs px-3 py-1.5 bg-neutral-100 hover:bg-primary-50 hover:text-primary-700 hover:border-primary-300 border border-neutral-200 rounded-full font-medium transition-all"
              >
                Last 30 Days
              </button>
            </div>
          </div>
        )}
      </PremiumCard>

      {/* Vendor Filter Section */}
      <PremiumCard variant="glass" className="p-4">
        <button
          onClick={() => toggleSection('vendor')}
          className="flex items-center justify-between w-full text-left mb-3 group"
        >
          <span className="text-sm font-semibold text-neutral-900 flex items-center gap-2">
            <span className="text-lg">🏢</span> Vendor
          </span>
          <span className="text-neutral-400 group-hover:text-neutral-600 transition-colors">
            {expandedSections.vendor ? (
              <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
              </svg>
            ) : (
              <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
              </svg>
            )}
          </span>
        </button>
        
        {expandedSections.vendor && (
          <div className="space-y-3 animate-slide-in">
            {/* Search box */}
            <input
              type="text"
              placeholder="Search vendors..."
              value={filters.searchVendor}
              onChange={(e) => setFilters(prev => ({ ...prev, searchVendor: e.target.value }))}
              className="input-premium w-full text-sm"
            />
            
            {/* Vendor checkboxes */}
            <div className="max-h-48 overflow-y-auto space-y-2 scrollbar-thin">
              {filteredVendors.length > 0 ? (
                filteredVendors.map((vendor, index) => (
                  <label 
                    key={vendor} 
                    className="flex items-center cursor-pointer hover:bg-neutral-50 p-2 rounded-lg transition-all group animate-fade-in"
                    style={{ animationDelay: `${index * 30}ms` } as React.CSSProperties}
                  >
                    <input
                      type="checkbox"
                      checked={filters.vendors.includes(vendor)}
                      onChange={() => toggleVendor(vendor)}
                      className="w-4 h-4 text-primary-600 rounded border-neutral-300 focus:ring-2 focus:ring-primary-400 flex-shrink-0"
                    />
                    <span className="ml-2 text-sm text-neutral-700 truncate flex-1" title={vendor}>
                      {vendor}
                    </span>
                  </label>
                ))
              ) : (
                <p className="text-sm text-neutral-500 italic text-center py-4">No vendors found</p>
              )}
            </div>
          </div>
        )}
      </PremiumCard>

      {/* Active Filters Summary */}
      {hasActiveFilters && (
        <PremiumCard variant="glass" className="p-4 animate-slide-up">
          <p className="text-xs font-semibold text-neutral-700 mb-3 flex items-center gap-2">
            <span className="text-base">✓</span> Active Filters
          </p>
          <div className="flex flex-wrap gap-2">
            {filters.status.map(status => (
              <span
                key={status}
                className="inline-flex items-center gap-1.5 text-xs bg-info-50 text-info-700 border border-info-200 px-2.5 py-1 rounded-full font-medium"
              >
                {status.replace(/_/g, ' ')}
                <button
                  onClick={() => toggleStatus(status)}
                  className="hover:text-info-900 transition-colors"
                >
                  <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                  </svg>
                </button>
              </span>
            ))}
            {filters.dateFrom && (
              <span className="inline-flex items-center gap-1.5 text-xs bg-success-50 text-success-700 border border-success-200 px-2.5 py-1 rounded-full font-medium">
                From: {filters.dateFrom}
                <button
                  onClick={() => setFilters(prev => ({ ...prev, dateFrom: '' }))}
                  className="hover:text-success-900 transition-colors"
                >
                  <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                  </svg>
                </button>
              </span>
            )}
            {filters.dateTo && (
              <span className="inline-flex items-center gap-1.5 text-xs bg-success-50 text-success-700 border border-success-200 px-2.5 py-1 rounded-full font-medium">
                To: {filters.dateTo}
                <button
                  onClick={() => setFilters(prev => ({ ...prev, dateTo: '' }))}
                  className="hover:text-success-900 transition-colors"
                >
                  <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                  </svg>
                </button>
              </span>
            )}
            {filters.vendors.map(vendor => (
              <span
                key={vendor}
                className="inline-flex items-center gap-1.5 text-xs bg-primary-50 text-primary-700 border border-primary-200 px-2.5 py-1 rounded-full font-medium"
              >
                {vendor}
                <button
                  onClick={() => toggleVendor(vendor)}
                  className="hover:text-primary-900 transition-colors"
                >
                  <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                  </svg>
                </button>
              </span>
            ))}
          </div>
        </PremiumCard>
      )}
    </aside>
  )
}
