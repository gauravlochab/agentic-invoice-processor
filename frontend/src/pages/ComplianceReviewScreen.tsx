import React, { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { Document, Page, pdfjs } from 'react-pdf';
import 'react-pdf/dist/Page/AnnotationLayer.css';
import 'react-pdf/dist/Page/TextLayer.css';
import { FieldMatchingTable, FieldMatchDetail } from '../components/FieldMatchingTable';

// Configure PDF.js worker - use local worker from node_modules
pdfjs.GlobalWorkerOptions.workerSrc = new URL(
  'pdfjs-dist/build/pdf.worker.min.mjs',
  import.meta.url
).toString();

interface Invoice {
  id: string;
  vendor_name: string;
  invoice_number: string;
  invoice_date: string;
  currency: string;
  total: number;
  status: string;
  file_key: string;
}

interface Discrepancy {
  field: string;
  severity: 'HIGH' | 'MEDIUM' | 'LOW';
  message: string;
  contract_value?: string;
  invoice_value?: string;
}

interface ContractMatch {
  match_score: number;
  matched_fields: string[];
  discrepancies: Discrepancy[];
}

interface ComplianceReviewScreenProps {
  invoiceId?: string;
  onApprove?: (id: string, comment?: string) => void;
  onReject?: (id: string, reason: string) => void;
  onEscalate?: (id: string, reason: string) => void;
  embedded?: boolean;
}

export const ComplianceReviewScreen: React.FC<ComplianceReviewScreenProps> = ({
  invoiceId: propInvoiceId,
  onApprove: propOnApprove,
  onReject: propOnReject,
  onEscalate: propOnEscalate,
  embedded = false
}) => {
  const { id: urlId } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const id = propInvoiceId || urlId;

  const [invoice, setInvoice] = useState<Invoice | null>(null);
  const [contractPdfUrl, setContractPdfUrl] = useState<string | null>(null);
  const [contractMatch, setContractMatch] = useState<ContractMatch | null>(null);
  const [fieldMatches, setFieldMatches] = useState<FieldMatchDetail[]>([]);
  const [pageNumber, setPageNumber] = useState(1);
  const [numPages, setNumPages] = useState<number | null>(null);
  const [scale, setScale] = useState(1.0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Modal states
  const [showRejectModal, setShowRejectModal] = useState(false);
  const [showEscalateModal, setShowEscalateModal] = useState(false);
  const [rejectReason, setRejectReason] = useState('');
  const [escalateReason, setEscalateReason] = useState('');
  const [submitting, setSubmitting] = useState(false);

  // Fetch invoice and contract data
  useEffect(() => {
    const fetchData = async () => {
      try {
        const token = localStorage.getItem('invoice_agent_token');
        
        // Fetch invoice with contract data
        const invoiceResponse = await fetch(`/api/v1/invoices/${id}`, {
          headers: {
            'Authorization': `Bearer ${token}`
          }
        });
        if (!invoiceResponse.ok) throw new Error('Failed to fetch invoice');
        const invoiceData = await invoiceResponse.json();
        setInvoice(invoiceData);

        // Fetch detailed contract comparison with field matching
        if (invoiceData.contract_id) {
          try {
            const comparisonResponse = await fetch(`/api/v1/contracts/invoices/${id}/comparison`, {
              headers: {
                'Authorization': `Bearer ${token}`
              }
            });
            
            if (comparisonResponse.ok) {
              const comparisonData = await comparisonResponse.json();
              
              // Set contract match data
              setContractMatch({
                match_score: comparisonData.match_score * 100, // Convert 0.67 to 67%
                matched_fields: [],
                discrepancies: comparisonData.discrepancies || []
              });
              
              // Set field matches if available
              if (comparisonData.field_matches) {
                setFieldMatches(comparisonData.field_matches);
              }
            }
          } catch (compErr) {
            console.error('Failed to fetch comparison data:', compErr);
            // Fallback to basic match data from invoice
            if (invoiceData.match_score !== undefined) {
              setContractMatch({
                match_score: invoiceData.match_score * 100,
                matched_fields: [],
                discrepancies: invoiceData.discrepancies || []
              });
            }
          }

          // Fetch contract details to get PDF
          const contractResponse = await fetch(`/api/v1/contracts/${invoiceData.contract_id}`, {
            headers: {
              'Authorization': `Bearer ${token}`
            }
          });
          
          if (contractResponse.ok) {
            const contractData = await contractResponse.json();
            if (contractData.file_key) {
              // Fetch contract PDF URL
              const pdfUrlResponse = await fetch(`/api/v1/invoices/documents/${contractData.file_key}/url`, {
                headers: {
                  'Authorization': `Bearer ${token}`
                }
              });
              if (pdfUrlResponse.ok) {
                const pdfUrlData = await pdfUrlResponse.json();
                setContractPdfUrl(pdfUrlData.url);
              }
            }
          }
        }

        setLoading(false);
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to load data');
        setLoading(false);
      }
    };

    if (id) fetchData();
  }, [id]);

  const onDocumentLoadSuccess = ({ numPages }: { numPages: number }) => {
    setNumPages(numPages);
  };

  const getMatchScoreColor = (score: number) => {
    if (score >= 90) return 'text-green-600 bg-green-50 border-green-200';
    if (score >= 70) return 'text-yellow-600 bg-yellow-50 border-yellow-200';
    return 'text-red-600 bg-red-50 border-red-200';
  };

  const getMatchScoreIcon = (score: number) => {
    if (score >= 90) return '✓';
    if (score >= 70) return '⚠️';
    return '❌';
  };

  const getSeverityColor = (severity: string) => {
    switch (severity) {
      case 'HIGH':
        return 'bg-red-100 border-red-300 text-red-800';
      case 'MEDIUM':
        return 'bg-yellow-100 border-yellow-300 text-yellow-800';
      case 'LOW':
        return 'bg-blue-100 border-blue-300 text-blue-800';
      default:
        return 'bg-gray-100 border-gray-300 text-gray-800';
    }
  };

  const handleApprove = async () => {
    setSubmitting(true);
    try {
      // If embedded mode with prop callback, use that
      if (embedded && propOnApprove && id) {
        propOnApprove(id, 'Approved at compliance review');
        return;
      }
      
      // Otherwise use default API call
      const token = localStorage.getItem('invoice_agent_token');
      const response = await fetch(`/api/v1/invoices/${id}/compliance/approve`, {
        method: 'POST',
        headers: { 
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify({
          comment: 'Approved at compliance review'
        })
      });

      if (!response.ok) throw new Error('Failed to approve invoice');

      alert('Invoice approved successfully! Export record created.');
      navigate('/inbox');
    } catch (err) {
      alert(err instanceof Error ? err.message : 'Failed to approve invoice');
    } finally {
      setSubmitting(false);
    }
  };

  const handleReject = async () => {
    if (rejectReason.length < 10) {
      alert('Please provide a detailed rejection reason (minimum 10 characters)');
      return;
    }

    setSubmitting(true);
    try {
      // If embedded mode with prop callback, use that
      if (embedded && propOnReject && id) {
        propOnReject(id, rejectReason);
        return;
      }
      
      // Otherwise use default API call
      const token = localStorage.getItem('invoice_agent_token');
      const response = await fetch(`/api/v1/invoices/${id}/compliance/reject`, {
        method: 'POST',
        headers: { 
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify({
          reason: rejectReason
        })
      });

      if (!response.ok) throw new Error('Failed to reject invoice');

      alert('Invoice rejected successfully.');
      navigate('/inbox');
    } catch (err) {
      alert(err instanceof Error ? err.message : 'Failed to reject invoice');
    } finally {
      setSubmitting(false);
      setShowRejectModal(false);
    }
  };

  const handleEscalate = async () => {
    if (escalateReason.length < 10) {
      alert('Please provide a detailed escalation reason (minimum 10 characters)');
      return;
    }

    setSubmitting(true);
    try {
      // If embedded mode with prop callback, use that
      if (embedded && propOnEscalate && id) {
        propOnEscalate(id, escalateReason);
        return;
      }
      
      // Otherwise use default API call
      const token = localStorage.getItem('invoice_agent_token');
      const response = await fetch(`/api/v1/invoices/${id}/compliance/escalate`, {
        method: 'POST',
        headers: { 
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify({
          reason: escalateReason
        })
      });

      if (!response.ok) throw new Error('Failed to escalate invoice');

      alert('Invoice escalated to senior review.');
      navigate('/inbox');
    } catch (err) {
      alert(err instanceof Error ? err.message : 'Failed to escalate invoice');
    } finally {
      setSubmitting(false);
      setShowEscalateModal(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-screen">
        <div className="text-xl">Loading compliance review...</div>
      </div>
    );
  }

  if (error || !invoice) {
    return (
      <div className="flex items-center justify-center min-h-screen">
        <div className="text-xl text-red-600">{error || 'Invoice not found'}</div>
      </div>
    );
  }

  return (
    <div className="flex flex-col h-screen">
      {/* Header */}
      <div className="bg-white border-b px-6 py-4">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold">Compliance Review</h1>
            <p className="text-gray-600">Invoice #{invoice.invoice_number}</p>
          </div>
          <div className="flex items-center gap-2">
            <span className="badge-premium-warning">PENDING COMPLIANCE</span>
          </div>
        </div>
      </div>

      {/* Main Content */}
      <div className="flex-1 flex overflow-hidden">
        {/* Left Panel - Contract PDF Viewer */}
        <div className="w-1/2 border-r flex flex-col bg-gray-50">
          <div className="p-4 bg-white border-b">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-semibold">Contract Document</h2>
              <div className="flex items-center gap-2">
                <button
                  onClick={() => setScale(Math.max(0.5, scale - 0.25))}
                  className="px-3 py-1 bg-gray-200 hover:bg-gray-300 rounded"
                  disabled={scale <= 0.5}
                >
                  −
                </button>
                <span className="text-sm font-medium w-16 text-center">
                  {Math.round(scale * 100)}%
                </span>
                <button
                  onClick={() => setScale(Math.min(2.0, scale + 0.25))}
                  className="px-3 py-1 bg-gray-200 hover:bg-gray-300 rounded"
                  disabled={scale >= 2.0}
                >
                  +
                </button>
              </div>
            </div>
          </div>

          <div className="flex-1 overflow-auto p-4 flex justify-center">
            {contractPdfUrl ? (
              <Document
                file={contractPdfUrl}
                onLoadSuccess={onDocumentLoadSuccess}
                loading={<div>Loading contract PDF...</div>}
                error={<div>Failed to load contract PDF</div>}
              >
                <Page
                  pageNumber={pageNumber}
                  scale={scale}
                  renderTextLayer={true}
                  renderAnnotationLayer={true}
                />
              </Document>
            ) : (
              <div className="text-gray-500 flex items-center justify-center h-full">
                <div className="text-center">
                  <p className="text-lg mb-2">⚠️ No Contract Available</p>
                  <p className="text-sm">Manual review required</p>
                </div>
              </div>
            )}
          </div>

          {numPages && numPages > 1 && (
            <div className="p-4 bg-white border-t flex items-center justify-center gap-4">
              <button
                onClick={() => setPageNumber(Math.max(1, pageNumber - 1))}
                className="px-4 py-2 bg-gray-200 hover:bg-gray-300 rounded"
                disabled={pageNumber <= 1}
              >
                Previous
              </button>
              <span className="text-sm">
                Page {pageNumber} of {numPages}
              </span>
              <button
                onClick={() => setPageNumber(Math.min(numPages, pageNumber + 1))}
                className="px-4 py-2 bg-gray-200 hover:bg-gray-300 rounded"
                disabled={pageNumber >= numPages}
              >
                Next
              </button>
            </div>
          )}
        </div>

        {/* Right Panel - Invoice Summary & Match Analysis */}
        <div className="w-1/2 flex flex-col">
          {/* Invoice Summary - Top Section (25% height) */}
          <div className="h-1/4 border-b bg-white p-6 overflow-auto">
            <h2 className="text-lg font-semibold mb-4">Invoice Summary</h2>
            <div className="grid grid-cols-2 gap-4 text-sm">
              <div>
                <span className="text-gray-600">Vendor:</span>
                <p className="font-medium">{invoice.vendor_name}</p>
              </div>
              <div>
                <span className="text-gray-600">Invoice #:</span>
                <p className="font-medium">{invoice.invoice_number}</p>
              </div>
              <div>
                <span className="text-gray-600">Date:</span>
                <p className="font-medium">{invoice.invoice_date}</p>
              </div>
              <div>
                <span className="text-gray-600">Amount:</span>
                <p className="font-medium text-lg">
                  {invoice.currency} {invoice.total.toLocaleString()}
                </p>
              </div>
            </div>
          </div>

          {/* Match Analysis - Bottom Section (75% height) */}
          <div className="flex-1 overflow-auto p-6 bg-gray-50">
            <h2 className="text-lg font-semibold mb-4">Contract Matching Analysis</h2>

            {contractMatch ? (
              <div className="space-y-4">
                {/* Field Matching Table - New Enhanced View */}
                {fieldMatches && fieldMatches.length > 0 ? (
                  <FieldMatchingTable
                    fieldMatches={fieldMatches}
                    overallScore={contractMatch.match_score}
                  />
                ) : (
                  <>
                    {/* Fallback to old view if no field matches available */}
                    <div className={`p-4 border-2 rounded-lg ${getMatchScoreColor(contractMatch.match_score)}`}>
                      <div className="flex items-center justify-between">
                        <span className="font-semibold">Match Score</span>
                        <span className="text-2xl font-bold flex items-center gap-2">
                          {getMatchScoreIcon(contractMatch.match_score)}
                          {contractMatch.match_score}%
                        </span>
                      </div>
                    </div>

                    {/* Discrepancies */}
                    {contractMatch.discrepancies && contractMatch.discrepancies.length > 0 ? (
                      <div className="bg-white p-4 rounded-lg border">
                        <h3 className="font-semibold text-red-700 mb-3 flex items-center gap-2">
                          <span>⚠️</span> Discrepancies ({contractMatch.discrepancies.length})
                        </h3>
                        <div className="space-y-3">
                          {contractMatch.discrepancies.map((disc, index) => (
                            <div
                              key={index}
                              className={`p-3 border-2 rounded-lg ${getSeverityColor(disc.severity)}`}
                            >
                              <div className="flex items-start justify-between mb-2">
                                <span className="font-semibold text-sm uppercase">{disc.severity}</span>
                                <span className="text-xs bg-white px-2 py-1 rounded">
                                  {disc.field}
                                </span>
                              </div>
                              <p className="text-sm mb-2">{disc.message}</p>
                              {(disc.contract_value || disc.invoice_value) && (
                                <div className="text-xs space-y-1 mt-2 pt-2 border-t border-current/20">
                                  {disc.contract_value && (
                                    <div>
                                      <span className="font-medium">Contract: </span>
                                      {disc.contract_value}
                                    </div>
                                  )}
                                  {disc.invoice_value && (
                                    <div>
                                      <span className="font-medium">Invoice: </span>
                                      {disc.invoice_value}
                                    </div>
                                  )}
                                </div>
                              )}
                            </div>
                          ))}
                        </div>
                      </div>
                    ) : (
                      <div className="bg-green-50 p-4 rounded-lg border border-green-200">
                        <p className="text-green-700 text-center">
                          ✓ No discrepancies found - all fields match contract
                        </p>
                      </div>
                    )}
                  </>
                )}
              </div>
            ) : (
              <div className="bg-yellow-50 p-6 rounded-lg border border-yellow-200 text-center">
                <p className="text-yellow-700 mb-2">⚠️ No Contract Match Data Available</p>
                <p className="text-sm text-yellow-600">Manual verification required</p>
              </div>
            )}
          </div>

          {/* Action Buttons */}
          <div className="p-6 bg-white border-t space-y-3">
            <button
              onClick={handleApprove}
              disabled={submitting}
              className="w-full px-4 py-3 bg-green-600 text-white rounded hover:bg-green-700 disabled:bg-gray-300 disabled:cursor-not-allowed transition font-semibold"
            >
              {submitting ? 'Processing...' : '✓ Approve Invoice'}
            </button>

            <div className="grid grid-cols-2 gap-3">
              <button
                onClick={() => setShowRejectModal(true)}
                disabled={submitting}
                className="px-4 py-3 bg-red-600 text-white rounded hover:bg-red-700 disabled:bg-gray-300 disabled:cursor-not-allowed transition font-semibold"
              >
                ✕ Reject
              </button>

              <button
                onClick={() => setShowEscalateModal(true)}
                disabled={submitting}
                className="px-4 py-3 bg-purple-600 text-white rounded hover:bg-purple-700 disabled:bg-gray-300 disabled:cursor-not-allowed transition font-semibold"
              >
                ⬆️ Escalate
              </button>
            </div>

            <button
              onClick={() => navigate('/inbox')}
              className="w-full px-4 py-3 border border-gray-300 rounded hover:bg-gray-50 transition"
            >
              Cancel
            </button>
          </div>
        </div>
      </div>

      {/* Reject Modal */}
      {showRejectModal && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
          <div className="bg-white rounded-lg p-6 max-w-md w-full mx-4">
            <h3 className="text-xl font-bold mb-4">Reject Invoice</h3>
            <p className="text-gray-600 mb-4">
              Please provide a detailed reason for rejecting this invoice:
            </p>
            <textarea
              value={rejectReason}
              onChange={(e) => setRejectReason(e.target.value)}
              placeholder="Enter rejection reason (minimum 10 characters)..."
              className="w-full px-3 py-2 border rounded min-h-32 focus:ring-2 focus:ring-red-400 focus:border-red-400"
              autoFocus
            />
            <div className="text-sm text-gray-500 mb-4">
              {rejectReason.length}/10 characters minimum
            </div>
            <div className="flex gap-3">
              <button
                onClick={() => setShowRejectModal(false)}
                className="flex-1 px-4 py-2 border border-gray-300 rounded hover:bg-gray-50 transition"
              >
                Cancel
              </button>
              <button
                onClick={handleReject}
                disabled={rejectReason.length < 10 || submitting}
                className="flex-1 px-4 py-2 bg-red-600 text-white rounded hover:bg-red-700 disabled:bg-gray-300 disabled:cursor-not-allowed transition"
              >
                {submitting ? 'Rejecting...' : 'Confirm Rejection'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Escalate Modal */}
      {showEscalateModal && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
          <div className="bg-white rounded-lg p-6 max-w-md w-full mx-4">
            <h3 className="text-xl font-bold mb-4">Escalate to Senior Review</h3>
            <p className="text-gray-600 mb-4">
              This invoice will be sent to a senior reviewer for final decision.
              Please provide a reason for escalation:
            </p>
            <textarea
              value={escalateReason}
              onChange={(e) => setEscalateReason(e.target.value)}
              placeholder="Enter escalation reason (minimum 10 characters)..."
              className="w-full px-3 py-2 border rounded min-h-32 focus:ring-2 focus:ring-purple-400 focus:border-purple-400"
              autoFocus
            />
            <div className="text-sm text-gray-500 mb-4">
              {escalateReason.length}/10 characters minimum
            </div>
            <div className="flex gap-3">
              <button
                onClick={() => setShowEscalateModal(false)}
                className="flex-1 px-4 py-2 border border-gray-300 rounded hover:bg-gray-50 transition"
              >
                Cancel
              </button>
              <button
                onClick={handleEscalate}
                disabled={escalateReason.length < 10 || submitting}
                className="flex-1 px-4 py-2 bg-purple-600 text-white rounded hover:bg-purple-700 disabled:bg-gray-300 disabled:cursor-not-allowed transition"
              >
                {submitting ? 'Escalating...' : 'Confirm Escalation'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
