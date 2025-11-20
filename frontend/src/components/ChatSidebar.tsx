/**
 * ChatGPT-style sidebar for chat session management with enhanced features
 * Displays list of chat sessions with create, select, and delete actions
 */

import { useState, useEffect } from 'react';
import type { ChatSession } from '../types/chat';

interface ChatSidebarProps {
  sessions: ChatSession[];
  currentSessionId: string | null;
  onSessionSelect: (sessionId: string) => void;
  onNewSession: () => void;
  onDeleteSession: (sessionId: string) => void;
  loading: boolean;
}

export function ChatSidebar({
  sessions,
  currentSessionId,
  onSessionSelect,
  onNewSession,
  onDeleteSession,
  loading,
}: ChatSidebarProps) {
  const [deleteConfirm, setDeleteConfirm] = useState<string | null>(null);
  const [isCollapsed, setIsCollapsed] = useState(true); // Start collapsed by default

  // Load collapsed state from localStorage
  useEffect(() => {
    const saved = localStorage.getItem('sidebar_collapsed');
    if (saved) {
      setIsCollapsed(saved === 'true');
    }
  }, []);

  // Save collapsed state to localStorage
  const toggleCollapse = () => {
    const newState = !isCollapsed;
    setIsCollapsed(newState);
    localStorage.setItem('sidebar_collapsed', String(newState));
  };

  const handleDelete = (sessionId: string, e: React.MouseEvent) => {
    e.stopPropagation();
    if (deleteConfirm === sessionId) {
      onDeleteSession(sessionId);
      setDeleteConfirm(null);
    } else {
      setDeleteConfirm(sessionId);
      // Auto-cancel after 3 seconds
      setTimeout(() => setDeleteConfirm(null), 3000);
    }
  };

  const getSessionIcon = (dateStr: string) => {
    const date = new Date(dateStr);
    const now = new Date();
    const diffMs = now.getTime() - date.getTime();
    const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));

    if (diffDays === 0) return '⚡'; // Today
    if (diffDays === 1) return '📝'; // Yesterday
    return '📅'; // Older
  };

  const formatDate = (dateStr: string) => {
    const date = new Date(dateStr);
    const now = new Date();
    const diffMs = now.getTime() - date.getTime();
    const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));

    if (diffDays === 0) {
      return date.toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit' });
    } else if (diffDays === 1) {
      return 'Yesterday';
    } else if (diffDays < 7) {
      return `${diffDays} days ago`;
    } else {
      return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
    }
  };

  if (isCollapsed) {
    return (
      <div className="flex flex-col h-full bg-gray-900 text-gray-100 w-16 border-r border-gray-700 transition-all duration-300 z-20 flex-shrink-0">
        <div className="p-3 border-b border-gray-700 flex justify-center">
          <button
            onClick={toggleCollapse}
            className="p-2 hover:bg-gray-800 rounded-lg transition-colors"
            title="Expand sidebar"
          >
            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 5l7 7-7 7M5 5l7 7-7 7" />
            </svg>
          </button>
        </div>
        <div className="flex-1 flex flex-col items-center gap-2 py-4">
          <button
            onClick={onNewSession}
            className="p-2 hover:bg-gray-800 rounded-lg transition-colors"
            title="New Chat"
          >
            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
            </svg>
          </button>
          <div className="text-xs text-gray-500 mt-2">
            {sessions.length}
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="flex flex-col h-full bg-gray-900 text-gray-100 w-64 border-r border-gray-700 transition-all duration-300 z-20 flex-shrink-0">
      {/* Header with New Chat button and collapse toggle */}
      <div className="p-3 border-b border-gray-700">
        <div className="flex items-center gap-2 mb-2">
          <button
            onClick={onNewSession}
            className="flex-1 flex items-center justify-center gap-2 px-4 py-2.5 bg-gray-800 hover:bg-gray-700 rounded-lg transition-colors font-medium"
          >
            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
            </svg>
            New Chat
          </button>
          <button
            onClick={toggleCollapse}
            className="p-2.5 hover:bg-gray-800 rounded-lg transition-colors"
            title="Collapse sidebar"
          >
            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M11 19l-7-7 7-7m8 14l-7-7 7-7" />
            </svg>
          </button>
        </div>
        {/* Session count badge */}
        <div className="text-xs text-gray-500 text-center">
          {sessions.length} conversation{sessions.length !== 1 ? 's' : ''}
        </div>
      </div>

      {/* Sessions List */}
      <div className="flex-1 overflow-y-auto">
        {loading ? (
          <div className="flex items-center justify-center p-8">
            <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-white"></div>
          </div>
        ) : sessions.length === 0 ? (
          <div className="p-6 text-center text-gray-400">
            <p className="text-sm">No conversations yet</p>
            <p className="text-xs mt-1">Click "New Chat" to start</p>
          </div>
        ) : (
          <div className="py-2">
            {sessions.map((session) => (
              <div
                key={session.id}
                className={`
                  group relative mx-2 mb-1 rounded-lg cursor-pointer transition-all
                  ${currentSessionId === session.id
                    ? 'bg-gray-800 text-white'
                    : 'hover:bg-gray-800/70 text-gray-300'
                  }
                `}
                onClick={() => onSessionSelect(session.id)}
                title={session.title}
              >
                <div className="flex items-start gap-2 p-3">
                  {/* Session icon based on age */}
                  <span className="text-base flex-shrink-0">
                    {getSessionIcon(session.updated_at)}
                  </span>

                  {/* Session info */}
                  <div className="flex-1 min-w-0">
                    <div className="text-sm font-medium truncate">
                      {session.title}
                    </div>
                    <div className="text-xs text-gray-500 mt-0.5">
                      {formatDate(session.updated_at)}
                      {session.message_count ? ` · ${session.message_count} msgs` : ''}
                    </div>
                  </div>

                  {/* Delete button */}
                  <button
                    onClick={(e) => handleDelete(session.id, e)}
                    className={`
                      flex-shrink-0 p-1 rounded hover:bg-gray-700 transition-colors
                      ${deleteConfirm === session.id ? 'text-red-400' : 'text-gray-500'}
                      opacity-0 group-hover:opacity-100
                    `}
                    title={deleteConfirm === session.id ? 'Click again to confirm' : 'Delete session'}
                  >
                    <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path 
                        strokeLinecap="round" 
                        strokeLinejoin="round" 
                        strokeWidth={2} 
                        d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" 
                      />
                    </svg>
                  </button>
                </div>

                {/* Active indicator */}
                {currentSessionId === session.id && (
                  <div className="absolute left-0 top-0 bottom-0 w-1 bg-blue-500 rounded-l-lg"></div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
