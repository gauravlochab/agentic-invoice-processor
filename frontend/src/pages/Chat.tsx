/**
 * Chat page - Conversational interface for invoice management with session persistence
 * Premium UI/UX Enhancement with glassmorphism and animations
 */
import React, { useState, useEffect } from 'react';
import Navigation from '../components/Navigation';
import ChatPanel from '../components/ChatPanel';
import { ChatSidebar } from '../components/ChatSidebar';
import { useChatSession } from '../hooks/useChatSession';
import { invoicesApi } from '../lib/api';
import { PremiumCard } from '../components/PremiumCard';

export default function Chat() {
  const {
    currentSession,
    sessions,
    messages,
    loading,
    loadingSessions,
    loadingMessages,
    sending,
    error,
    createSession,
    switchSession,
    sendMessage,
    deleteSession,
  } = useChatSession();

  // Invoice stats state
  const [invoices, setInvoices] = useState<any[]>([]);
  const [loadingInvoices, setLoadingInvoices] = useState(false);

  // Fetch invoices for stats
  useEffect(() => {
    const fetchInvoices = async () => {
      try {
        setLoadingInvoices(true);
        const data = await invoicesApi.list({});
        setInvoices(data);
      } catch (err) {
        console.error('Failed to fetch invoices:', err);
      } finally {
        setLoadingInvoices(false);
      }
    };
    fetchInvoices();
    
    // Scroll to top on mount to ensure stats are visible
    window.scrollTo(0, 0);
  }, []);

  // Calculate stats
  const stats = {
    total: invoices.length,
    pending: invoices.filter(i => i.status && i.status.includes('PENDING')).length,
    approved: invoices.filter(i => i.status === 'APPROVED').length,
    rejected: invoices.filter(i => i.status === 'REJECTED').length
  };

  const handleSendMessage = async (message: string) => {
    try {
      await sendMessage(message);
    } catch (err) {
      console.error('Failed to send message:', err);
    }
  };

  const handleNewSession = async () => {
    try {
      await createSession('New Conversation');
    } catch (err) {
      console.error('Failed to create session:', err);
    }
  };

  const handleSessionSelect = async (sessionId: string) => {
    try {
      await switchSession(sessionId);
    } catch (err) {
      console.error('Failed to switch session:', err);
    }
  };

  const handleDeleteSession = async (sessionId: string) => {
    try {
      await deleteSession(sessionId);
    } catch (err) {
      console.error('Failed to delete session:', err);
    }
  };

  // Quick action suggestions
  const suggestions = [
    { text: 'Show me all pending accuracy invoices', icon: '📋' },
    { text: "What's the status of my recent invoices?", icon: '🔍' },
    { text: 'List invoices by vendor', icon: '🏢' },
  ];

  // Show loading state on initial load
  if (loading) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-neutral-50 via-primary-50/30 to-neutral-100">
        <Navigation />
        <main className="flex items-center justify-center h-[calc(100vh-4rem)]">
          <PremiumCard className="p-12 text-center">
            <div className="animate-spin rounded-full h-16 w-16 border-4 border-primary-500 border-t-transparent mx-auto mb-4"></div>
            <p className="text-neutral-600 font-medium text-lg">Loading chat sessions...</p>
          </PremiumCard>
        </main>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-neutral-50 via-primary-50/30 to-neutral-100">
      <Navigation />
      
      <main className="h-[calc(100vh-4rem)] flex overflow-hidden">
        {/* Sidebar */}
        <ChatSidebar
          sessions={sessions}
          currentSessionId={currentSession?.id || null}
          onSessionSelect={handleSessionSelect}
          onNewSession={handleNewSession}
          onDeleteSession={handleDeleteSession}
          loading={loadingSessions}
        />

        {/* Main Chat Area */}
        <div className="flex-1 flex flex-col overflow-hidden">
          {/* Premium Stats Cards Header */}
          <div className="flex-shrink-0 bg-white/50 backdrop-blur-sm border-b border-neutral-200/50 px-6 py-4">
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
              <PremiumCard className="stat-card p-4">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-xs font-medium text-neutral-500 mb-1">Total Invoices</p>
                    <p className="text-2xl font-bold text-neutral-900">{stats.total}</p>
                  </div>
                  <div className="text-2xl opacity-20">📊</div>
                </div>
              </PremiumCard>

              <PremiumCard className="stat-card p-4">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-xs font-medium text-neutral-500 mb-1">Pending Review</p>
                    <p className="text-2xl font-bold text-warning-600">{stats.pending}</p>
                  </div>
                  <div className="text-2xl opacity-20">⏳</div>
                </div>
              </PremiumCard>

              <PremiumCard className="stat-card p-4">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-xs font-medium text-neutral-500 mb-1">Approved</p>
                    <p className="text-2xl font-bold text-success-600">{stats.approved}</p>
                  </div>
                  <div className="text-2xl opacity-20">✅</div>
                </div>
              </PremiumCard>

              <PremiumCard className="stat-card p-4">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-xs font-medium text-neutral-500 mb-1">Rejected</p>
                    <p className="text-2xl font-bold text-error-600">{stats.rejected}</p>
                  </div>
                  <div className="text-2xl opacity-20">❌</div>
                </div>
              </PremiumCard>
            </div>
          </div>

          {/* Error Banner */}
          {error && (
            <div className="bg-error-50 border-b border-error-200 px-6 py-3 animate-slide-in">
              <p className="text-sm text-error-800 font-medium">
                ⚠️ {error}
              </p>
            </div>
          )}

          {/* Chat Panel */}
          <div className="flex-1 overflow-hidden">
            {!currentSession ? (
              <div className="h-full flex items-center justify-center p-8 animate-fade-in">
                <div className="text-center max-w-2xl">
                  {/* Animated gradient background circle */}
                  <div className="relative inline-block mb-8">
                    <div className="absolute inset-0 bg-gradient-to-br from-primary-400 to-primary-600 rounded-full blur-2xl opacity-20 animate-pulse-soft"></div>
                    <div className="relative text-7xl animate-bounce-soft">💬</div>
                  </div>

                  <h2 className="text-3xl font-bold text-neutral-900 mb-3">
                    Welcome to Invoice Chat
                  </h2>
                  <p className="text-neutral-600 text-lg mb-8">
                    Start a new conversation to ask questions, manage invoices, and get insights through natural language.
                  </p>
                  
                  <button
                    onClick={handleNewSession}
                    className="btn-primary text-lg"
                  >
                    <span className="text-xl mr-2">✨</span> Start New Chat
                  </button>

                  {/* Premium Suggestion Cards */}
                  <div className="mt-16">
                    <h3 className="text-sm font-semibold text-neutral-700 mb-4 flex items-center justify-center gap-2">
                      <span className="text-lg">💡</span> Try asking:
                    </h3>
                    <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                      {suggestions.map((suggestion, index) => (
                        <PremiumCard
                          key={index}
                          className="p-5 cursor-pointer group animate-slide-up"
                          style={{ animationDelay: `${index * 100}ms` } as React.CSSProperties}
                          onClick={() => {
                            handleNewSession();
                            // After session creation, send the message
                            setTimeout(() => handleSendMessage(suggestion.text), 500);
                          }}
                        >
                          <div className="text-3xl mb-3 group-hover:scale-110 transition-transform duration-200">
                            {suggestion.icon}
                          </div>
                          <p className="text-sm text-neutral-700 font-medium leading-relaxed">
                            "{suggestion.text}"
                          </p>
                        </PremiumCard>
                      ))}
                    </div>
                  </div>
                </div>
              </div>
            ) : (
              <ChatPanel
                messages={messages.map(m => ({
                  role: m.role,
                  content: m.content,
                  timestamp: m.timestamp,
                }))}
                onSendMessage={handleSendMessage}
                loading={sending || loadingMessages}
                sessionTitle={currentSession.title}
              />
            )}
          </div>
        </div>
      </main>
    </div>
  );
}
