/**
 * Invoice Detail page with review interface.
 * Apolis design system with gold branding.
 */
import React, { useState, useEffect } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { invoicesApi } from '../lib/api'
import { getCurrentUser } from '../lib/auth'
import logo from '../assets/apolisrises_logo.jpeg'

export default function InvoiceDetail() {
  const { id } = useParams<{ id: string }>()
  const [invoice, setInvoice] = useState<any>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [corrections, setCorrections] = useState<any>({})
  const [comment, setComment] = useState('')
  const navigate = useNavigate()
  const user = getCurrentUser()

  useEffect(() => {
    if (id) {
      fetchInvoice()
    }
  }, [id])

  const fetchInvoice = async () => {
    try {
      setLoading(true)
      const data = await invoicesApi.get(id!)
      setInvoice(data)
    } catch (err: any) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  const handleFieldChange = (field: string, value: any) => {
    setCorrections({ ...corrections, [field]: value })
  }

  const handleApprove = async () => {
    try {
      if (invoice.status === 'PENDING_ACCURACY') {
        await invoicesApi.approveAccuracy(id!, { corrections, comment })
        alert('Accuracy approved! Moving to compliance review.')
      } else if (invoice.status === 'PENDING_COMPLIANCE') {
        await invoicesApi.approveCompliance(id!, comment)
        alert('Compliance approved! Invoice completed.')
      }
      navigate('/dashboard')
    } catch (err: any) {
      alert(`Error: ${err.message}`)
    }
  }

  const handleReject = async () => {
    const reason = prompt('Rejection reason:')
    if (!reason) return

    try {
      await invoicesApi.rejectCompliance(id!, reason)
      alert('Invoice rejected.')
      navigate('/dashboard')
    } catch (err: any) {
      alert(`Error: ${err.message}`)
    }
  }

  const handleEscalate = async () => {
    const reason = prompt('Escalation reason:')
    if (!reason) return

    try {
      await invoicesApi.escalate(id!, reason)
      alert('Invoice escalated to senior review.')
      navigate('/dashboard')
    } catch (err: any) {
      alert(`Error: ${err.message}`)
    }
  }

  if (loading) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-gray-50 to-gray-100 flex items-center justify-center">
        <div className="text-center">
          <div className="inline-block animate-spin h-12 w-12 border-4 border-primary-600 border-t-transparent rounded-full"></div>
          <p className="mt-4 text-gray-500">Loading invoice...</p>
        </div>
      </div>
    )
  }

  if (error || !invoice) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-gray-50 to-gray-100 flex items-center justify-center">
        <div className="bg-white rounded-lg shadow-md border border-gray-200 p-8 max-w-md">
          <p className="text-red-600">Error: {error || 'Invoice not found'}</p>
          <button
            onClick={() => navigate('/dashboard')}
            className="mt-4 text-primary-600 hover:text-primary-700 font-medium"
          >
            ← Back to Dashboard
          </button>
        </div>
      </div>
    )
  }

  const getStatusBadge = (status: string) => {
    const badges: Record<string, string> = {
      'PENDING_ACCURACY': 'bg-yellow-100 text-yellow-800',
      'PENDING_COMPLIANCE': 'bg-orange-100 text-orange-800',
      'APPROVED': 'bg-green-100 text-green-800',
      'REJECTED': 'bg-red-100 text-red-800',
      'ESCALATED': 'bg-purple-100 text-purple-800',
    }
    return badges[status] || 'bg-gray-100 text-gray-800'
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-gray-50 to-gray-100">
      {/* Header */}
      <header className="bg-white border-b border-gray-200 shadow-sm">
        <div className="max-w-7xl mx-auto px-6 py-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-4">
              <button
                onClick={() => navigate('/dashboard')}
                className="text-gray-600 hover:text-gray-900 transition-colors"
              >
                ← Back
              </button>
              <div className="flex items-center gap-3">
                <img src={logo} alt="Apolis Logo" className="w-8 h-8 rounded-lg" />
                <div>
                  <h1 className="text-lg font-bold gradient-text">Invoice Review</h1>
                  <p className="text-xs text-gray-500">ID: {id?.slice(0, 8)}...</p>
                </div>
              </div>
            </div>
            <span className={`px-3 py-1 rounded-full text-xs font-medium ${getStatusBadge(invoice.status)}`}>
              {invoice.status}
            </span>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-6 py-8">
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Left Column - Invoice Details (2/3 width) */}
          <div className="lg:col-span-2 space-y-6">
            {/* Document Info Panel */}
            <div className="bg-white rounded-lg shadow-md border border-gray-200 p-6">
              <h2 className="text-lg font-semibold text-gray-900 mb-4">Document Information</h2>
            
            <div className="space-y-4">
              <div>
                <label className="text-sm font-medium text-gray-500">Document ID</label>
                <p className="text-sm text-gray-900 font-mono">{invoice.document_id}</p>
              </div>
              
              <div>
                <label className="text-sm font-medium text-gray-500">File</label>
                <p className="text-sm text-gray-900">{invoice.file_key}</p>
              </div>

              {invoice.extracted_json?.raw_text && (
                <div>
                  <label className="text-sm font-medium text-gray-500">Extracted Text (Preview)</label>
                  <div className="mt-1 p-3 bg-gray-50 rounded border border-gray-200 max-h-40 overflow-y-auto scrollbar-thin">
                    <p className="text-xs text-gray-700 whitespace-pre-wrap font-mono">
                      {invoice.extracted_json.raw_text.slice(0, 500)}...
                    </p>
                  </div>
                </div>
              )}
              </div>
            </div>
            
            {/* Invoice Details Panel */}
            <div className="bg-white rounded-lg shadow-md border border-gray-200 p-6">
              <h2 className="text-lg font-semibold text-gray-900 mb-4">Invoice Details</h2>
            
            <div className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Vendor Name</label>
                <input
                  type="text"
                  value={corrections.vendor_name || invoice.vendor_name || ''}
                  onChange={(e) => handleFieldChange('vendor_name', e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Invoice Number</label>
                <input
                  type="text"
                  value={corrections.invoice_number || invoice.invoice_number || ''}
                  onChange={(e) => handleFieldChange('invoice_number', e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                />
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Invoice Date</label>
                  <input
                    type="date"
                    value={corrections.invoice_date || invoice.invoice_date || ''}
                    onChange={(e) => handleFieldChange('invoice_date', e.target.value)}
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Currency</label>
                  <input
                    type="text"
                    value={corrections.currency || invoice.currency || ''}
                    onChange={(e) => handleFieldChange('currency', e.target.value)}
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                  />
                </div>
              </div>

              <div className="grid grid-cols-3 gap-4">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Subtotal</label>
                  <input
                    type="number"
                    step="0.01"
                    value={corrections.subtotal || invoice.subtotal || ''}
                    onChange={(e) => handleFieldChange('subtotal', parseFloat(e.target.value))}
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Tax</label>
                  <input
                    type="number"
                    step="0.01"
                    value={corrections.tax || invoice.tax || ''}
                    onChange={(e) => handleFieldChange('tax', parseFloat(e.target.value))}
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Total</label>
                  <input
                    type="number"
                    step="0.01"
                    value={corrections.total || invoice.total || ''}
                    onChange={(e) => handleFieldChange('total', parseFloat(e.target.value))}
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500 focus:border-primary-500 font-semibold"
                  />
                </div>
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Comment (Optional)</label>
                <textarea
                  value={comment}
                  onChange={(e) => setComment(e.target.value)}
                  rows={3}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                  placeholder="Add any notes or comments..."
                />
              </div>
              </div>
            </div>
          </div>

          {/* Right Column - Contract Analysis (1/3 width) */}
          <div className="lg:col-span-1">
            {invoice.extracted_json?.contract_match && (
              <div className="bg-white rounded-lg shadow-md border border-gray-200 p-6 sticky top-6">
                <div className="flex items-center justify-between mb-4">
                  <h2 className="text-lg font-semibold text-gray-900">Contract Analysis</h2>
                  {invoice.extracted_json.contract_match.match_score >= 0.9 ? (
                    <span className="px-2 py-1 bg-green-100 text-green-800 text-xs font-bold rounded">
                      MATCH: {(invoice.extracted_json.contract_match.match_score * 100).toFixed(0)}%
                    </span>
                  ) : invoice.extracted_json.contract_match.match_score >= 0.7 ? (
                    <span className="px-2 py-1 bg-yellow-100 text-yellow-800 text-xs font-bold rounded">
                      MATCH: {(invoice.extracted_json.contract_match.match_score * 100).toFixed(0)}%
                    </span>
                  ) : (
                    <span className="px-2 py-1 bg-red-100 text-red-800 text-xs font-bold rounded">
                      MATCH: {(invoice.extracted_json.contract_match.match_score * 100).toFixed(0)}%
                    </span>
                  )}
                </div>
                
                {invoice.extracted_json.contract_match.status === 'NO_CONTRACT' ? (
                  <div className="p-4 bg-yellow-50 border border-yellow-200 rounded-lg">
                    <p className="text-sm text-yellow-800">
                      ⚠️ No active contract found for this vendor. Please verify terms manually.
                    </p>
                  </div>
                ) : (
                  <div className="space-y-4">
                    {invoice.extracted_json.contract_match.discrepancies && invoice.extracted_json.contract_match.discrepancies.length > 0 ? (
                      <div className="space-y-2">
                        <p className="text-sm font-medium text-gray-700">Discrepancies Found:</p>
                        {invoice.extracted_json.contract_match.discrepancies.map((disc: any, idx: number) => (
                          <div key={idx} className={`p-3 rounded border ${
                            disc.severity === 'high' ? 'bg-red-50 border-red-200' : 'bg-yellow-50 border-yellow-200'
                          }`}>
                            <div className="flex items-center gap-2">
                              <span className="text-xs font-bold uppercase tracking-wider">
                                {disc.severity}
                              </span>
                              <span className="text-sm font-semibold">{disc.field}</span>
                            </div>
                            <p className="text-xs mt-1 text-gray-600">{disc.message}</p>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <div className="p-4 bg-green-50 border border-green-200 rounded-lg flex items-center gap-3">
                        <span className="text-green-600 text-xl">✓</span>
                        <p className="text-sm text-green-800">
                          Invoice matches contract terms perfectly.
                        </p>
                      </div>
                    )}
                    
                    <div className="text-xs text-gray-500 pt-2 border-t border-gray-100">
                      Contract ID: {invoice.extracted_json.contract_match.contract_id}
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>

        {/* Line Items */}
        {invoice.line_items && invoice.line_items.length > 0 && (
          <div className="mt-6 bg-white rounded-lg shadow-md border border-gray-200 overflow-hidden">
            <div className="px-6 py-4 border-b border-gray-200 bg-gradient-to-r from-gray-50 to-white">
              <h3 className="font-semibold text-gray-900">Line Items</h3>
            </div>
            <div className="p-6">
              <table className="w-full">
                <thead className="bg-gray-50">
                  <tr>
                    <th className="px-4 py-2 text-left text-xs font-medium text-gray-500">Description</th>
                    <th className="px-4 py-2 text-left text-xs font-medium text-gray-500">Quantity</th>
                    <th className="px-4 py-2 text-left text-xs font-medium text-gray-500">Unit Price</th>
                    <th className="px-4 py-2 text-left text-xs font-medium text-gray-500">Amount</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-200">
                  {invoice.line_items.map((item: any, index: number) => (
                    <tr key={index}>
                      <td className="px-4 py-3 text-sm text-gray-900">{item.description}</td>
                      <td className="px-4 py-3 text-sm text-gray-600">{item.quantity || '-'}</td>
                      <td className="px-4 py-3 text-sm text-gray-600">{item.unit_price || '-'}</td>
                      <td className="px-4 py-3 text-sm font-semibold text-gray-900">{item.amount}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* Action Buttons */}
        <div className="mt-8 bg-white rounded-lg shadow-md border border-gray-200 p-6">
          <h3 className="font-semibold text-gray-900 mb-4">Review Actions</h3>
          
          {/* Quick Access to Dedicated Review Screens */}
          {(invoice.status === 'PENDING_ACCURACY' || invoice.status === 'PENDING_COMPLIANCE') && (
            <div className="mb-6 p-4 bg-blue-50 border border-blue-200 rounded-lg">
              <p className="text-sm font-medium text-blue-900 mb-3">
                💡 Use our dedicated review screens for the best experience:
              </p>
              <div className="flex gap-3">
                {invoice.status === 'PENDING_ACCURACY' && (
                  <button
                    onClick={() => navigate(`/invoices/${id}/accuracy-review`)}
                    className="bg-gradient-to-r from-blue-600 to-blue-500 text-white px-6 py-2.5 rounded-lg shadow-md hover:shadow-lg hover:scale-105 transition-all duration-200 font-semibold text-sm"
                  >
                    📋 Open Accuracy Review →
                  </button>
                )}
                {invoice.status === 'PENDING_COMPLIANCE' && (
                  <button
                    onClick={() => navigate(`/invoices/${id}/compliance-review`)}
                    className="bg-gradient-to-r from-blue-600 to-blue-500 text-white px-6 py-2.5 rounded-lg shadow-md hover:shadow-lg hover:scale-105 transition-all duration-200 font-semibold text-sm"
                  >
                    🔍 Open Compliance Review →
                  </button>
                )}
              </div>
            </div>
          )}
          
          <div className="flex flex-wrap gap-3">
            {(invoice.status === 'PENDING_ACCURACY' || invoice.status === 'PENDING_COMPLIANCE') && (
              <button
                onClick={handleApprove}
                className="bg-gradient-to-r from-green-600 to-green-500 text-white px-6 py-3 rounded-lg shadow-md hover:shadow-lg hover:scale-105 transition-all duration-200 font-semibold"
              >
                ✅ Approve
              </button>
            )}

            {invoice.status === 'PENDING_COMPLIANCE' && (
              <>
                <button
                  onClick={handleReject}
                  className="bg-gradient-to-r from-red-600 to-red-500 text-white px-6 py-3 rounded-lg shadow-md hover:shadow-lg hover:scale-105 transition-all duration-200 font-semibold"
                >
                  ❌ Reject
                </button>
                <button
                  onClick={handleEscalate}
                  className="bg-gradient-to-r from-purple-600 to-purple-500 text-white px-6 py-3 rounded-lg shadow-md hover:shadow-lg hover:scale-105 transition-all duration-200 font-semibold"
                >
                  ⬆️ Escalate to Senior
                </button>
              </>
            )}

            <button
              onClick={() => navigate('/dashboard')}
              className="bg-gray-100 text-gray-700 px-6 py-3 rounded-lg hover:bg-gray-200 transition-all font-medium"
            >
              Cancel
            </button>
          </div>

          {Object.keys(corrections).length > 0 && (
            <div className="mt-4 p-4 bg-yellow-50 border border-yellow-200 rounded-lg">
              <p className="text-sm font-medium text-yellow-800">
                ⚠️ You have made {Object.keys(corrections).length} correction(s)
              </p>
            </div>
          )}
        </div>
      </main>
    </div>
  )
}
