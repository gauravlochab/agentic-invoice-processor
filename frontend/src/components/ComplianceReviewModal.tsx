import React from 'react';
import { ComplianceReviewModalProps } from '../types/chat';
import { ComplianceReviewScreen } from '../pages/ComplianceReviewScreen';

/**
 * Modal wrapper for ComplianceReviewScreen
 * Opens as full-screen overlay with close functionality
 */
export const ComplianceReviewModal: React.FC<ComplianceReviewModalProps> = ({
  isOpen,
  invoiceId,
  onClose,
  onApprove,
  onReject,
  onEscalate,
}) => {
  if (!isOpen) return null;

  const handleApprove = (id: string, comment?: string) => {
    onApprove(id, comment);
    onClose();
  };

  const handleReject = (id: string, reason: string) => {
    if (onReject) {
      onReject(id, reason);
    }
    onClose();
  };

  const handleEscalate = (id: string, reason: string) => {
    if (onEscalate) {
      onEscalate(id, reason);
    }
    onClose();
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm">
      <div className="relative w-[95vw] h-[95vh] bg-white rounded-lg shadow-2xl overflow-auto">
        {/* Close button */}
        <button
          onClick={onClose}
          className="absolute top-4 right-4 z-10 px-4 py-2 bg-gray-100 hover:bg-gray-200 rounded-lg text-sm font-medium transition-colors shadow-md"
          aria-label="Close modal"
        >
          ✕ Close
        </button>

        {/* ComplianceReviewScreen embedded */}
        <ComplianceReviewScreen
          invoiceId={invoiceId}
          onApprove={handleApprove}
          onReject={handleReject}
          onEscalate={handleEscalate}
          embedded={true}
        />
      </div>
    </div>
  );
};

export default ComplianceReviewModal;
