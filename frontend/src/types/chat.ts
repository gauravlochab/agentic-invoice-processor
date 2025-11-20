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

export interface ChatMessage {
  id: string;
  session_id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: string;
  metadata?: Record<string, any>;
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
