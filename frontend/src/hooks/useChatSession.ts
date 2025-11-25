/**
 * Custom React hook for managing chat sessions and messages
 * Provides centralized state management for chat functionality
 */

import { useState, useEffect, useCallback } from 'react';
import { chatApi } from '../lib/api';
import type {
  ChatSession,
  ChatMessage,
  ChatSessionsResponse,
  ChatMessagesResponse,
  SendMessageResponse,
} from '../types/chat';

interface UseChatSessionReturn {
  // Session state
  currentSession: ChatSession | null;
  sessions: ChatSession[];
  messages: ChatMessage[];
  quickReplies: string[];
  
  // Loading states
  loading: boolean;
  loadingSessions: boolean;
  loadingMessages: boolean;
  sending: boolean;
  
  // Error state
  error: string | null;
  
  // Actions
  createSession: (title?: string) => Promise<void>;
  switchSession: (sessionId: string) => Promise<void>;
  sendMessage: (message: string) => Promise<void>;
  deleteSession: (sessionId: string) => Promise<void>;
  updateSessionTitle: (sessionId: string, title: string) => Promise<void>;
  refreshSessions: () => Promise<void>;
}

const CURRENT_SESSION_KEY = 'chat_current_session_id';

export function useChatSession(): UseChatSessionReturn {
  // State
  const [currentSession, setCurrentSession] = useState<ChatSession | null>(null);
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [quickReplies, setQuickReplies] = useState<string[]>([]);
  
  // Loading states
  const [loading, setLoading] = useState(true);
  const [loadingSessions, setLoadingSessions] = useState(false);
  const [loadingMessages, setLoadingMessages] = useState(false);
  const [sending, setSending] = useState(false);
  
  // Error state
  const [error, setError] = useState<string | null>(null);

  // Load sessions on mount
  const loadSessions = useCallback(async () => {
    try {
      setLoadingSessions(true);
      setError(null);
      
      const response: ChatSessionsResponse = await chatApi.getSessions();
      setSessions(response.sessions);
      
      // Try to restore last session from localStorage
      const lastSessionId = localStorage.getItem(CURRENT_SESSION_KEY);
      if (lastSessionId && response.sessions.some(s => s.id === lastSessionId)) {
        // Load that session
        await loadSession(lastSessionId);
      } else if (response.sessions.length > 0) {
        // Load most recent session
        await loadSession(response.sessions[0].id);
      }
    } catch (err) {
      console.error('Failed to load sessions:', err);
      setError(err instanceof Error ? err.message : 'Failed to load sessions');
    } finally {
      setLoadingSessions(false);
      setLoading(false);
    }
  }, []);

  // Load messages for a specific session
  const loadSession = useCallback(async (sessionId: string) => {
    try {
      setLoadingMessages(true);
      setError(null);
      
      const response: ChatMessagesResponse = await chatApi.getMessages(sessionId);
      setCurrentSession(response.session);
      setMessages(response.messages);
      
      // Save to localStorage
      localStorage.setItem(CURRENT_SESSION_KEY, sessionId);
    } catch (err) {
      console.error('Failed to load session:', err);
      setError(err instanceof Error ? err.message : 'Failed to load session');
    } finally {
      setLoadingMessages(false);
    }
  }, []);

  // Create new session
  const createSession = useCallback(async (title?: string) => {
    try {
      setError(null);
      
      const newSession: ChatSession = await chatApi.createSession(title);
      
      // Add to sessions list
      setSessions(prev => [newSession, ...prev]);
      
      // Switch to new session
      setCurrentSession(newSession);
      setMessages([]);
      
      // Save to localStorage
      localStorage.setItem(CURRENT_SESSION_KEY, newSession.id);
    } catch (err) {
      console.error('Failed to create session:', err);
      setError(err instanceof Error ? err.message : 'Failed to create session');
      throw err;
    }
  }, []);

  // Switch to different session
  const switchSession = useCallback(async (sessionId: string) => {
    if (currentSession?.id === sessionId) return;
    
    await loadSession(sessionId);
  }, [currentSession, loadSession]);

  // Send message in current session
  const sendMessage = useCallback(async (message: string) => {
    if (!currentSession) {
      throw new Error('No session selected');
    }
    
    try {
      setSending(true);
      setError(null);
      
      // Optimistically add user message
      const userMessage: ChatMessage = {
        id: `temp-${Date.now()}`,
        session_id: currentSession.id,
        role: 'user',
        content: message,
        timestamp: new Date().toISOString(),
      };
      setMessages(prev => [...prev, userMessage]);
      
      // Send to API
      const response: SendMessageResponse = await chatApi.sendMessage(message, currentSession.id);
      
      // DEBUG: Log the API response
      console.log('=== useChatSession DEBUG ===');
      console.log('API Response:', response);
      console.log('Response has metadata?', !!response.metadata);
      console.log('Response metadata:', response.metadata);
      console.log('============================');
      
      // Replace temp user message with real one and add assistant response
      setMessages(prev => {
        const withoutTemp = prev.filter(m => m.id !== userMessage.id);
        const newMessages: ChatMessage[] = [
          ...withoutTemp,
          {
            id: response.user_message_id,
            session_id: currentSession.id,
            role: 'user' as const,
            content: message,
            timestamp: response.timestamp,
          },
          {
            id: response.assistant_message_id,
            session_id: currentSession.id,
            role: 'assistant' as const,
            content: response.response,
            timestamp: response.timestamp,
            metadata: response.metadata,
          },
        ];
        
        // DEBUG: Log what we're setting in state
        console.log('=== Setting messages in state ===');
        console.log('New assistant message:', newMessages[newMessages.length - 1]);
        console.log('Has metadata in state?', !!newMessages[newMessages.length - 1].metadata);
        console.log('=================================');
        
        return newMessages;
      });
      
      // Update session in list (move to top, update timestamp)
      setSessions(prev => {
        const updated = prev.map(s => 
          s.id === currentSession.id 
            ? { ...s, updated_at: response.timestamp, message_count: (s.message_count || 0) + 2 }
            : s
        );
        // Sort by updated_at desc
        return updated.sort((a, b) => 
          new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime()
        );
      });
      
      // Update quick replies if provided
      if (response.quick_replies && response.quick_replies.length > 0) {
        setQuickReplies(response.quick_replies);
      }
      
    } catch (err) {
      console.error('Failed to send message:', err);
      setError(err instanceof Error ? err.message : 'Failed to send message');
      
      // Remove optimistic message on error
      setMessages(prev => prev.filter(m => !m.id.startsWith('temp-')));
      
      throw err;
    } finally {
      setSending(false);
    }
  }, [currentSession]);

  // Delete session
  const deleteSession = useCallback(async (sessionId: string) => {
    try {
      setError(null);
      
      await chatApi.deleteSession(sessionId);
      
      // Remove from list
      setSessions(prev => prev.filter(s => s.id !== sessionId));
      
      // If deleting current session, switch to another
      if (currentSession?.id === sessionId) {
        const remaining = sessions.filter(s => s.id !== sessionId);
        if (remaining.length > 0) {
          await loadSession(remaining[0].id);
        } else {
          setCurrentSession(null);
          setMessages([]);
          localStorage.removeItem(CURRENT_SESSION_KEY);
        }
      }
    } catch (err) {
      console.error('Failed to delete session:', err);
      setError(err instanceof Error ? err.message : 'Failed to delete session');
      throw err;
    }
  }, [currentSession, sessions, loadSession]);

  // Update session title
  const updateSessionTitle = useCallback(async (sessionId: string, title: string) => {
    try {
      setError(null);
      
      const updated: ChatSession = await chatApi.updateSession(sessionId, title);
      
      // Update in list
      setSessions(prev => prev.map(s => s.id === sessionId ? updated : s));
      
      // Update current if it's the current session
      if (currentSession?.id === sessionId) {
        setCurrentSession(updated);
      }
    } catch (err) {
      console.error('Failed to update session title:', err);
      setError(err instanceof Error ? err.message : 'Failed to update session title');
      throw err;
    }
  }, [currentSession]);

  // Refresh sessions list
  const refreshSessions = useCallback(async () => {
    await loadSessions();
  }, [loadSessions]);

  // Load sessions on mount
  useEffect(() => {
    loadSessions();
  }, [loadSessions]);

  return {
    currentSession,
    sessions,
    messages,
    quickReplies,
    loading,
    loadingSessions,
    loadingMessages,
    sending,
    error,
    createSession,
    switchSession,
    sendMessage,
    deleteSession,
    updateSessionTitle,
    refreshSessions,
  };
}
