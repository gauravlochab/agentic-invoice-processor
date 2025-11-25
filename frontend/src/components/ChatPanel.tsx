/**
 * ChatPanel component - Conversational interface for invoice management
 * Premium UI/UX Enhancement with glassmorphism, animations, and modern design
 */
import React, { useState, useRef, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import ReactMarkdown from 'react-markdown'
import { PremiumCard } from './PremiumCard'
import { InvoiceActionCard } from './InvoiceActionCard'
import { AccuracyReviewModal } from './AccuracyReviewModal'
import { ComplianceReviewModal } from './ComplianceReviewModal'

interface Message {
  role: 'user' | 'assistant'
  content: string
  timestamp: string
  metadata?: any
}

interface ChatPanelProps {
  messages: Message[]
  onSendMessage: (message: string) => void
  loading: boolean
  sessionTitle?: string
}

export default function ChatPanel({ messages, onSendMessage, loading, sessionTitle }: ChatPanelProps) {
  const navigate = useNavigate()
  const [input, setInput] = useState('')
  const [copiedIndex, setCopiedIndex] = useState<number | null>(null)
  const messagesEndRef = useRef<HTMLDivElement>(null)
  
  // Modal state
  const [showAccuracyModal, setShowAccuracyModal] = useState(false)
  const [showComplianceModal, setShowComplianceModal] = useState(false)
  const [activeInvoiceId, setActiveInvoiceId] = useState<string | null>(null)

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }

  useEffect(() => {
    scrollToBottom()
  }, [messages])

  const copyToClipboard = async (content: string, index: number) => {
    try {
      await navigator.clipboard.writeText(content)
      setCopiedIndex(index)
      setTimeout(() => setCopiedIndex(null), 2000)
    } catch (err) {
      console.error('Failed to copy:', err)
    }
  }

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (!input.trim() || loading) return
    onSendMessage(input.trim())
    setInput('')
  }

  const quickActions = [
    { icon: '📋', title: 'View Pending', prompt: 'Show me all pending invoices that need review' },
    { icon: '✅', title: 'Approve or Reject', prompt: 'What invoices are ready for approval?' },
    { icon: '🔍', title: 'Search & Filter', prompt: 'Find invoices from a specific vendor' },
    { icon: '📊', title: 'Invoice Status', prompt: 'What is the current status of my invoices?' },
  ]

  const suggestedCommands = [
    'Show me all pending accuracy invoices',
    'List invoices with status PENDING_COMPLIANCE',
    'What pending invoices do we have?',
  ]

  // Modal handlers
  const handleOpenAccuracyReview = (invoiceId: string) => {
    setActiveInvoiceId(invoiceId)
    setShowAccuracyModal(true)
  }

  const handleOpenComplianceReview = (invoiceId: string) => {
    setActiveInvoiceId(invoiceId)
    setShowComplianceModal(true)
  }

  const handleCloseModal = () => {
    setShowAccuracyModal(false)
    setShowComplianceModal(false)
    setActiveInvoiceId(null)
  }

  const handleApproveFromModal = async (invoiceId: string, comment?: string) => {
    handleCloseModal()
    // Send approval message to chat
    onSendMessage(`Approve invoice ${invoiceId}${comment ? ` with comment: ${comment}` : ''}`)
  }

  const handleRejectFromModal = async (invoiceId: string, reason: string) => {
    handleCloseModal()
    // Send rejection message to chat
    onSendMessage(`Reject invoice ${invoiceId} with reason: ${reason}`)
  }

  const handleEscalateFromModal = async (invoiceId: string, reason: string) => {
    handleCloseModal()
    // Send escalation message to chat
    onSendMessage(`Escalate invoice ${invoiceId} with reason: ${reason}`)
  }

  const handleReviewClick = (invoiceId: string, stage: 'accuracy' | 'compliance') => {
    if (stage === 'accuracy') {
      handleOpenAccuracyReview(invoiceId)
    } else {
      handleOpenComplianceReview(invoiceId)
    }
  }

  // Detect review stage from metadata
  const getReviewStage = (metadata: any): 'accuracy' | 'compliance' | undefined => {
    if (metadata?.related_resource?.review_data) {
      return metadata.related_resource.review_data.review_stage
    }
    return undefined
  }

  return (
    <div className="flex flex-col h-full bg-gradient-to-b from-white to-neutral-50">
      {/* Messages Area */}
      <div className="flex-1 overflow-y-auto p-6 space-y-6 scrollbar-thin">
        {messages.length === 0 ? (
          <div className="text-center py-12 animate-fade-in">
            <div className="relative inline-block mb-8">
              <div className="absolute inset-0 bg-gradient-to-br from-primary-400 to-primary-600 rounded-full blur-xl opacity-20 animate-pulse-soft"></div>
              <div className="relative text-6xl">🤖</div>
            </div>
            <h3 className="text-2xl font-bold text-neutral-900 mb-4">Welcome to Invoice Assistant!</h3>
            <p className="text-neutral-600 mb-8">How can I help you manage your invoices today?</p>
            
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 max-w-2xl mx-auto">
              {quickActions.map((action, index) => (
                <PremiumCard
                  key={index}
                  className="p-6 cursor-pointer group text-left animate-slide-up"
                  style={{ animationDelay: `${index * 100}ms` } as React.CSSProperties}
                  onClick={() => setInput(action.prompt)}
                >
                  <div className="text-4xl mb-3 group-hover:scale-110 transition-transform duration-200">
                    {action.icon}
                  </div>
                  <p className="text-base font-semibold text-neutral-900 mb-1">{action.title}</p>
                  <p className="text-sm text-neutral-600">{action.prompt}</p>
                </PremiumCard>
              ))}
            </div>
          </div>
        ) : (
          <>
            {messages.map((message, index) => {
              // DEBUG LOGGING
              if (message.role === 'assistant') {
                console.log('=== ASSISTANT MESSAGE DEBUG ===');
                console.log('Message index:', index);
                console.log('Has metadata?', !!message.metadata);
                console.log('Has related_resource?', !!message.metadata?.related_resource);
                console.log('Has invoice_data?', !!message.metadata?.related_resource?.invoice_data);
                console.log('Full metadata:', message.metadata);
                console.log('Review stage:', getReviewStage(message.metadata));
                console.log('================================');
              }
              
              return (
              <div
                key={index}
                className={`flex ${message.role === 'user' ? 'justify-end' : 'justify-start'} animate-slide-in`}
                style={{ animationDelay: `${index * 50}ms` } as React.CSSProperties}
              >
                <div className={`flex gap-3 max-w-[85%] ${message.role === 'user' ? 'flex-row-reverse' : 'flex-row'}`}>
                  {/* Avatar */}
                  <div className={`flex-shrink-0 w-10 h-10 rounded-xl flex items-center justify-center text-xl ${
                    message.role === 'user' 
                      ? 'bg-primary-500 text-neutral-900 shadow-md' 
                      : 'bg-gradient-to-br from-neutral-100 to-neutral-200 text-neutral-700 border border-neutral-300'
                  }`}>
                    {message.role === 'user' ? '👤' : '🤖'}
                  </div>

                  {/* Message Bubble */}
                  <div className="group relative">
                    <div
                      className={`relative rounded-2xl px-5 py-4 ${
                        message.role === 'user'
                          ? 'bg-primary-500 text-neutral-900 shadow-elevation-2'
                          : 'glass-strong border border-neutral-200 text-neutral-900 shadow-soft'
                      }`}
                    >
                      <div className="flex items-start gap-3">
                        <div className="flex-1 min-w-0">
                          {message.role === 'assistant' ? (
                            <div className="prose prose-sm max-w-none prose-neutral">
                              <ReactMarkdown
                                components={{
                                  p: ({ children }) => <p className="text-sm mb-3 last:mb-0 leading-relaxed">{children}</p>,
                                  ul: ({ children }) => <ul className="text-sm list-disc list-inside mb-3 space-y-1">{children}</ul>,
                                  ol: ({ children }) => <ol className="text-sm list-decimal list-inside mb-3 space-y-1">{children}</ol>,
                                  li: ({ children }) => <li className="mb-1">{children}</li>,
                                  code: ({ children }) => <code className="bg-neutral-200 text-neutral-800 px-2 py-0.5 rounded text-xs font-mono">{children}</code>,
                                  pre: ({ children }) => <pre className="bg-neutral-800 text-neutral-100 p-3 rounded-lg text-xs overflow-x-auto mb-3 border border-neutral-700">{children}</pre>,
                                  strong: ({ children }) => <strong className="font-semibold text-neutral-900">{children}</strong>,
                                  em: ({ children }) => <em className="italic">{children}</em>,
                                }}
                              >
                                {message.content}
                              </ReactMarkdown>
                            </div>
                          ) : (
                            <p className="text-sm whitespace-pre-wrap leading-relaxed">{message.content}</p>
                          )}
                          <p className={`text-xs mt-2 ${message.role === 'user' ? 'text-primary-100' : 'text-neutral-500'}`}>
                            {new Date(message.timestamp).toLocaleTimeString()}
                          </p>
                        </div>
                      </div>
                      
                      {/* Premium Action Card */}
                      {message.metadata?.related_resource?.invoice_data && (
                        <div className="mt-3 animate-slide-up" style={{ animationDelay: '200ms' } as React.CSSProperties}>
                          <InvoiceActionCard
                            invoice={message.metadata.related_resource.invoice_data}
                            onApprove={async (invoiceId) => {
                              try {
                                const response = await fetch(`/api/v1/invoices/${invoiceId}/approve`, {
                                  method: 'POST',
                                  headers: { 'Content-Type': 'application/json' },
                                });
                                if (response.ok) {
                                  alert('Invoice approved successfully!');
                                  window.location.reload();
                                } else {
                                  throw new Error('Failed to approve invoice');
                                }
                              } catch (error) {
                                alert('Failed to approve invoice. Please try again.');
                                console.error('Approval error:', error);
                              }
                            }}
                            onReviewClick={handleReviewClick}
                            reviewStage={getReviewStage(message.metadata)}
                            showActions={true}
                          />
                        </div>
                      )}
                      
                      {/* Copy button for assistant messages */}
                      {message.role === 'assistant' && (
                        <button
                          onClick={() => copyToClipboard(message.content, index)}
                          className="absolute top-3 right-3 p-2 rounded-lg hover:bg-neutral-100 opacity-0 group-hover:opacity-100 transition-all duration-200 btn-icon"
                          title={copiedIndex === index ? 'Copied!' : 'Copy message'}
                        >
                          {copiedIndex === index ? (
                            <svg className="w-4 h-4 text-success-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                            </svg>
                          ) : (
                            <svg className="w-4 h-4 text-neutral-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z" />
                            </svg>
                          )}
                        </button>
                      )}
                    </div>
                  </div>
                </div>
              </div>
            )})}
            
            {/* Loading Indicator */}
            {loading && (
              <div className="flex justify-start animate-slide-in">
                <div className="flex gap-3 max-w-[85%]">
                  <div className="flex-shrink-0 w-10 h-10 rounded-xl flex items-center justify-center text-xl bg-gradient-to-br from-neutral-100 to-neutral-200 text-neutral-700 border border-neutral-300">
                    🤖
                  </div>
                  <div className="glass-strong border border-neutral-200 rounded-2xl px-5 py-4 shadow-soft">
                    <div className="flex items-center gap-3">
                      <div className="flex gap-1.5">
                        <div className="w-2.5 h-2.5 bg-primary-500 rounded-full animate-bounce" style={{ animationDelay: '0ms' } as React.CSSProperties}></div>
                        <div className="w-2.5 h-2.5 bg-primary-500 rounded-full animate-bounce" style={{ animationDelay: '150ms' } as React.CSSProperties}></div>
                        <div className="w-2.5 h-2.5 bg-primary-500 rounded-full animate-bounce" style={{ animationDelay: '300ms' } as React.CSSProperties}></div>
                      </div>
                      <span className="text-sm text-neutral-600 font-medium">AI is thinking...</span>
                    </div>
                  </div>
                </div>
              </div>
            )}
          </>
        )}
        <div ref={messagesEndRef} />
      </div>

      {/* Premium Input Area */}
      <div className="flex-shrink-0 border-t border-neutral-200/50 bg-white/80 backdrop-blur-md p-6">
        <form onSubmit={handleSubmit} className="flex gap-3 mb-3">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask me anything about invoices..."
            disabled={loading}
            className="input-premium flex-1"
          />
          <button
            type="submit"
            disabled={!input.trim() || loading}
            className="btn-primary px-8"
          >
            {loading ? (
              <span className="flex items-center gap-2">
                <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin"></div>
              </span>
            ) : (
              <span className="flex items-center gap-2">
                Send
                <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 19l9 2-9-18-9 18 9-2zm0 0v-8" />
                </svg>
              </span>
            )}
          </button>
        </form>
        
        {/* Quick Suggestions */}
        {messages.length > 0 && (
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-medium text-neutral-500">Quick actions:</span>
            {suggestedCommands.slice(0, 3).map((cmd, idx) => (
              <button
                key={idx}
                onClick={() => setInput(cmd)}
                className="px-3 py-1.5 text-xs font-medium bg-white border border-neutral-200 rounded-full hover:border-primary-400 hover:bg-primary-50 hover:text-primary-700 transition-all duration-200 shadow-sm hover:shadow-md"
              >
                {cmd}
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Review Modals */}
      {activeInvoiceId && (
        <>
          <AccuracyReviewModal
            isOpen={showAccuracyModal}
            invoiceId={activeInvoiceId}
            onClose={handleCloseModal}
            onApprove={handleApproveFromModal}
            onReject={handleRejectFromModal}
          />
          <ComplianceReviewModal
            isOpen={showComplianceModal}
            invoiceId={activeInvoiceId}
            onClose={handleCloseModal}
            onApprove={handleApproveFromModal}
            onReject={handleRejectFromModal}
            onEscalate={handleEscalateFromModal}
          />
        </>
      )}
    </div>
  )
}
