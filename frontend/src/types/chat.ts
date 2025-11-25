/**
 * TypeScript type definitions for chat session management
 */

export interface ChatSession {
  id: string;
  user_id: string;
  title: string;
  created_at: string;
  updated_at: string;
  message_count?: number;
  last_message_preview?: string;
}

export interface Discrepancy {
  field: string;
  severity: 'HIGH' | 'MEDIUM' | 'LOW';
  message: string;
  contract_value?: string;
  invoice_value?: string;
  details?: string;
}

export interface ReviewMetadata {
  type: 'accuracy_review' | 'compliance_review';
  invoice_id: string;
  invoice_number: string;
  vendor_name: string;
  total: number;
  currency: string;
  status: string;
  ocr_confidence?: number;
  match_score?: number;
  discrepancies?: Discrepancy[];
  review_stage: 'accuracy' | 'compliance';
}

export interface ChatMessage {
  id: string;
  session_id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: string;
  metadata?: {
    related_resource?: {
      type: 'invoice';
      id: string;
      action: 'view' | 'review_accuracy' | 'review_compliance';
      has_warning: boolean;
      invoice_data?: {
        id: string;
        invoice_number: string;
        vendor_name: string;
        total: number;
        currency: string;
        status: string;
      };
      review_data?: {
        review_stage: 'accuracy' | 'compliance';
      };
    };
  };
}

export interface CreateSessionRequest {
  title?: string;
}

export interface SendMessageRequest {
  message: string;
  session_id: string;
}

export interface SendMessageResponse {
  response: string;
  timestamp: string;
  session_id: string;
  user_message_id: string;
  assistant_message_id: string;
  quick_replies?: string[];
  metadata?: Record<string, any>;
}

export interface ChatSessionsResponse {
  sessions: ChatSession[];
  total: number;
}

export interface ChatMessagesResponse {
  messages: ChatMessage[];
  session: ChatSession;
}

export interface UpdateSessionRequest {
  title: string;
}

// Modal props for review screens
export interface AccuracyReviewModalProps {
  isOpen: boolean;
  invoiceId: string;
  onClose: () => void;
  onApprove: (invoiceId: string) => void;
  onReject?: (invoiceId: string, reason: string) => void;
}

export interface ComplianceReviewModalProps {
  isOpen: boolean;
  invoiceId: string;
  onClose: () => void;
  onApprove: (invoiceId: string, comment?: string) => void;
  onReject?: (invoiceId: string, reason: string) => void;
  onEscalate?: (invoiceId: string, reason: string) => void;
}
