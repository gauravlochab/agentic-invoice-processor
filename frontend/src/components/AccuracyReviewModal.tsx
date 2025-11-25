import React from 'react';
import { AccuracyReviewModalProps } from '../types/chat';
import { AccuracyReviewScreen } from '../pages/AccuracyReviewScreen';

/**
 * Modal wrapper for AccuracyReviewScreen
 * Opens as full-screen overlay with close functionality
 */
export const AccuracyReviewModal: React.FC<AccuracyReviewModalProps> = ({
  isOpen,
  invoiceId,
  onClose,
  onApprove,
  onReject,
}) => {
  if (!isOpen) return null;

  const handleApprove = (id: string) => {
    onApprove(id);
    onClose();
  };

  const handleReject = (id: string, reason: string) => {
    if (onReject) {
      onReject(id, reason);
    }
    onClose();
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm">">">">">">">
      <div className="relative w-[95vw] h- h5vh] bg-white rounded-lg shadow-2xl overflow-auto">- h5vh] bg-white rounded-lg shadow-2xl overflow-auto">- h5vh] bg-white rounded-lg shadow-2xl overflow-auto">- h5vh] bg-white rounded-lg shadow-2xl overflow-auto">- h5vh] bg-white rounded-lg shadow-2xl overflow-auto">- h5vh] bg-white rounded-lg shadow-2xl overflow-auto">-[95vh] bg-white rounded-lg shadow-2xl overflow-auto">
        {/* Close button */}
        <button
          onClick={onClose}
          className="absolute top-4 right-4 z-10 px-4 py-2 bg-gray-100 hover:bg-gray-200 rounded-lg text-sm font-medium transition-colors shadow-md"s shadow-md"s shadow-md"s shadow-md"s shadow-md"s shadow-md"s shadow-md"
          aria-label="Close modal"
        >
loe
        </button>

        {/* AccuracyReviewScreen embedded */}
        <AccuracyReviewScreen
          invoiceId={invoiceId}
          onApprove={handleApprove}
          onReject={handleReject}
          embedded={true}
        />
      </div>
    </div>
  );
};

export default AccuracyReviewModal;
