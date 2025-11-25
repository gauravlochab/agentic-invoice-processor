import React from 'react';
import { useNavigate } from 'react-router-dom';
import { StatusBadge } from './AnimatedBadge';

interface InvoiceActionCardProps {
  invoice: {
    id: string;
    invoice_number: string;
    vendor_name: string;
    total: number;
    currency: string;
    status: string;
  };
  onApprove?: (invoiceId: string) => void;
  onReviewClick?: (invoiceId: string, stage: 'accuracy' | 'compliance') => void;
  showActions?: boolean;
  reviewStage?: 'accuracy' | 'compliance';
}

/**
 * InvoiceActionCard - Interactive card displayed in chat
 * 
 * Features:
 * - Premium glassmorphism design
 * - Quick action buttons
 * - Status badge
 * - Hover effects
 * - Gold gradient accents (Apolis design)
 */
export const InvoiceActionCard: React.FC<InvoiceActionCardProps> = ({
  invoice,
  onApprove,
  onReviewClick,
  showActions = true,
  reviewStage
}) => {
  const navigate = useNavigate();

  const handleReview = () => {
    if (invoice.status === 'PENDING_ACCURACY') {
      navigate(`/invoices/${invoice.id}/accuracy-review`);
    } else if (invoice.status === 'PENDING_COMPLIANCE') {
      navigate(`/invoices/${invoice.id}/compliance-review`);
    } else {
      navigate(`/invoices/${invoice.id}`);
    }
  };

  const handleReviewDetails = () => {
    // DEBUG: Check what props we're receiving
    console.log('=== INVOICE ACTION CARD DEBUG ===');
    console.log('onReviewClick exists?', !!onReviewClick);
    console.log('reviewStage value:', reviewStage);
    console.log('Will open modal?', !!(onReviewClick && reviewStage));
    console.log('=================================');
    
    // If we have a review callback and stage, use modal
    if (onReviewClick && reviewStage) {
      console.log('✅ Opening modal for invoice:', invoice.id, 'Stage:', reviewStage);
      onReviewClick(invoice.id, reviewStage);
    } else {
      console.log('❌ Navigating to review page instead');
      console.log('Missing:', !onReviewClick ? 'onReviewClick' : 'reviewStage');
      // Otherwise, navigate to review page
      handleReview();
    }
  };

  const handleApprove = () => {
    if (onApprove) {
      onApprove(invoice.id);
    }
  };

  const handleViewDetails = () => {
    navigate(`/invoices/${invoice.id}`);
  };

  const canApprove = invoice.status === 'PENDING_ACCURACY' || invoice.status === 'PENDING_COMPLIANCE';
  
  // Determine button text based on review stage
  const getReviewButtonText = () => {
    if (reviewStage === 'accuracy') {
      return '🔍 Review Details';
    } else if (reviewStage === 'compliance') {
      return '📋 Review Contract';
    }
    return '📋 Review';
  };

  return (
    <div className="relative group">
      {/* Premium glassmorphism card with gold gradient border */}
      <div className="absolute -inset-0.5 bg-gradient-to-r from-yellow-400 via-yellow-500 to-yellow-600 rounded-xl opacity-30 group-hover:opacity-50 blur transition duration-300"></div>
      
      <div className="relative bg-white/90 backdrop-blur-sm border border-gray-200 rounded-xl p-4 shadow-lg hover:shadow-xl transition-all duration-300">
        {/* Header with invoice icon and status */}
        <div className="flex items-start justify-between mb-3">
          <div className="flex items-center gap-2">
            <div className="w-10 h-10 bg-gradient-to-br from-yellow-400 to-yellow-600 rounded-lg flex items-center justify-center text-white text-xl shadow-md">
              📄
            </div>
            <div>
              <h3 className="font-bold text-gray-900">
                Invoice #{invoice.invoice_number}
              </h3>
              <p className="text-xs text-gray-500">ID: {invoice.id.slice(0, 8)}...</p>
            </div>
          </div>
          <StatusBadge status={invoice.status} />
        </div>

        {/* Divider with gradient */}
        <div className="h-px bg-gradient-to-r from-transparent via-gray-300 to-transparent mb-3"></div>

        {/* Invoice Details */}
        <div className="space-y-2 mb-4">
          <div className="flex justify-between text-sm">
            <span className="text-gray-600">Vendor:</span>
            <span className="font-semibold text-gray-900 truncate ml-2 max-w-[200px]" title={invoice.vendor_name}>
              {invoice.vendor_name}
            </span>
          </div>
          <div className="flex justify-between text-sm">
            <span className="text-gray-600">Amount:</span>
            <span className="font-bold text-lg text-gray-900">
              {invoice.currency} {invoice.total.toLocaleString()}
            </span>
          </div>
        </div>

        {/* Action Buttons */}
        {showActions && (
          <div className="flex gap-2">
            <button
              onClick={handleReviewDetails}
              className="flex-1 px-4 py-2.5 bg-gradient-to-r from-blue-500 to-blue-600 text-white rounded-lg hover:from-blue-600 hover:to-blue-700 transition-all duration-200 font-medium text-sm shadow-md hover:shadow-lg transform hover:-translate-y-0.5"
            >
              {getReviewButtonText()}
            </button>
            
            {canApprove && onApprove && (
              <button
                onClick={handleApprove}
                className="flex-1 px-4 py-2.5 bg-gradient-to-r from-green-500 to-green-600 text-white rounded-lg hover:from-green-600 hover:to-green-700 transition-all duration-200 font-medium text-sm shadow-md hover:shadow-lg transform hover:-translate-y-0.5"
              >
                ✓ Approve
              </button>
            )}
            
            <button
              onClick={handleViewDetails}
              className="px-4 py-2.5 bg-gradient-to-r from-gray-500 to-gray-600 text-white rounded-lg hover:from-gray-600 hover:to-gray-700 transition-all duration-200 font-medium text-sm shadow-md hover:shadow-lg transform hover:-translate-y-0.5"
            >
              →
            </button>
          </div>
        )}

        {/* Decorative corner accent */}
        <div className="absolute top-0 right-0 w-20 h-20 bg-gradient-to-br from-yellow-400/20 to-transparent rounded-xl transform rotate-45 translate-x-10 -translate-y-10 pointer-events-none"></div>
      </div>
    </div>
  );
};
