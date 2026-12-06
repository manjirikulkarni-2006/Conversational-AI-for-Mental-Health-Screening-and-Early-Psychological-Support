import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  AlertTriangle,
  BookOpen,
  Bot,
  ChevronDown,
  ChevronUp,
  ClipboardCheck,
  MessageSquarePlus,
  RefreshCw,
  Send,
  ShieldAlert,
  Sparkles,
  Trash2,
  User as UserIcon,
} from 'lucide-react';
import { AppShell } from '../components/layout/AppShell';
import { Badge, Button, Card, EmptyState, LoadingSpinner } from '../components/common/UI';
import { CrisisSupportPanel } from '../components/common/CrisisSupportPanel';
import { chatService } from '../services/chatService';
import { emergencyContactService } from '../services/emergencyContactService';
import { getErrorMessage } from '../services/api';
import { useToast } from '../context/ToastContext';
import { formatDateTime } from '../utils/dateTime';
function SourceReferences({ sources }) {
  const [open, setOpen] = useState(false);
  if (!sources || sources.length === 0) return null;

  return (
    <div className="mt-3 pt-2.5 border-t border-[#E5E1D8]/80">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="inline-flex items-center gap-1.5 text-xs font-medium text-[#65558F] hover:text-[#55477B] cursor-pointer"
      >
        <BookOpen className="h-3.5 w-3.5" />
        <span>
          {sources.length} Evidence-Informed Source{sources.length > 1 ? 's' : ''} Referenced
        </span>
        {open ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
      </button>

      {open && (
        <div className="mt-2 space-y-2">
          {sources.map((src, idx) => (
            <div
              key={`${src.title}-${idx}`}
              className="rounded-xl bg-[#FAF9F6] border border-[#E5E1D8] p-2.5 text-xs"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold text-[#222629]">{src.title}</span>
                <Badge tone="lavender">{Math.round((src.relevance_score || 0) * 100)}% match</Badge>
              </div>
              <p className="text-[11px] text-[#5A626A] mt-0.5">
                {src.source} · {src.category?.replace(/_/g, ' ')}
              </p>
              {src.excerpt && (
                <p className="text-[#4C535A] mt-1.5 leading-relaxed italic">&ldquo;{src.excerpt}&rdquo;</p>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function RecommendationCards({ recommendations }) {
  if (!recommendations || recommendations.length === 0) return null;

  return (
    <div className="mt-3 pt-2.5 border-t border-[#E5E1D8]/80 grid grid-cols-1 sm:grid-cols-2 gap-2.5">
      {recommendations.map((rec) => {
        const isExercise = rec.type === 'exercise';
        const target = isExercise ? `/exercises/${rec.id}` : `/assessments?start=${rec.id}`;
        return (
          <Link
            key={`${rec.type}-${rec.id}`}
            to={target}
            className="block rounded-xl p-3 bg-[#F0F5F2]/80 hover:bg-[#DFEAE3]/70 border border-[#C3D8CB] transition-colors"
          >
            <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wide text-[#375345]">
              {isExercise ? <Sparkles className="h-3.5 w-3.5" /> : <ClipboardCheck className="h-3.5 w-3.5" />}
              <span>{isExercise ? 'Suggested CBT Exercise' : 'Suggested Screening'}</span>
            </div>
            <p className="text-xs font-semibold text-[#222629] mt-1">{rec.title}</p>
            <p className="text-[11px] text-[#5A626A] mt-0.5 leading-snug">{rec.reason}</p>
          </Link>
        );
      })}
    </div>
  );
}

export default function Chat() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [conversations, setConversations] = useState([]);
  const [activeConversationId, setActiveConversationId] = useState(() => {
    const param = searchParams.get('conversation');
    return param ? Number(param) : null;
  });
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [loadingConvs, setLoadingConvs] = useState(true);
  const [loadingMessages, setLoadingMessages] = useState(false);
  const [sending, setSending] = useState(false);
  const [lastFailedPrompt, setLastFailedPrompt] = useState('');
  const [chatError, setChatError] = useState('');
  const [emergencyContacts, setEmergencyContacts] = useState([]);
  const [loadingContacts, setLoadingContacts] = useState(false);
  const [contactsLoaded, setContactsLoaded] = useState(false);

  const bottomRef = useRef(null);
  const { showToast } = useToast();

  const safetyMessages = useMemo(
    () => messages.filter((m) => m.role === 'safety' || m.is_safety_triggered),
    [messages]
  );
  const hasSafetyActive = safetyMessages.length > 0;
  const latestSafetyMessageId = hasSafetyActive
    ? safetyMessages[safetyMessages.length - 1].id
    : null;

  const loadEmergencyContacts = useCallback(async () => {
    setLoadingContacts(true);
    try {
      const data = await emergencyContactService.list();
      setEmergencyContacts(data.contacts || []);
      setContactsLoaded(true);
    } catch {
      // Do not block crisis support if emergency contacts fail to fetch
      setEmergencyContacts([]);
    } finally {
      setLoadingContacts(false);
    }
  }, []);

  useEffect(() => {
    if (hasSafetyActive && !contactsLoaded && !loadingContacts) {
      loadEmergencyContacts();
    }
  }, [hasSafetyActive, contactsLoaded, loadingContacts, loadEmergencyContacts]);

  const handleSafetyCheckinUpdated = (updatedMessage) => {
    setMessages((prev) =>
      prev.map((m) => (m.id === updatedMessage.id ? updatedMessage : m))
    );
  };

  const loadConversations = async () => {
    setLoadingConvs(true);
    try {
      const list = await chatService.listConversations();
      setConversations(list);
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not load conversation history.'), 'error');
    } finally {
      setLoadingConvs(false);
    }
  };

  const loadConversationMessages = async (convId) => {
    if (!convId) {
      setMessages([]);
      return;
    }
    setLoadingMessages(true);
    setChatError('');
    try {
      const detail = await chatService.getConversation(convId);
      setMessages(detail.messages || []);
    } catch (err) {
      setChatError(getErrorMessage(err, 'Could not load this conversation.'));
    } finally {
      setLoadingMessages(false);
    }
  };

  useEffect(() => {
    loadConversations();
  }, []);

  useEffect(() => {
    if (activeConversationId) {
      loadConversationMessages(activeConversationId);
    } else {
      setMessages([]);
    }
  }, [activeConversationId]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, sending]);

  const handleNewConversation = () => {
    setActiveConversationId(null);
    setMessages([]);
    setChatError('');
    setLastFailedPrompt('');
    setSearchParams({});
  };

  const handleSelectConversation = (id) => {
    setActiveConversationId(id);
    setChatError('');
    setLastFailedPrompt('');
    setSearchParams({ conversation: String(id) });
  };

  const handleDeleteConversation = async (e, id) => {
    e.stopPropagation();
    try {
      await chatService.deleteConversation(id);
      setConversations((prev) => prev.filter((c) => c.id !== id));
      if (activeConversationId === id) {
        handleNewConversation();
      }
      showToast('Conversation deleted.', 'success');
    } catch (err) {
      showToast(getErrorMessage(err, 'Failed to delete conversation.'), 'error');
    }
  };

  const sendMessage = async (textOverride = null) => {
    const text = (textOverride ?? input).trim();
    if (!text || sending) return;

    setSending(true);
    setChatError('');
    setLastFailedPrompt('');
    if (textOverride === null) {
      setInput('');
    }

    const optimisticId = `temp-${Date.now()}`;
    const optimisticUserMsg = {
      id: optimisticId,
      role: 'user',
      content: text,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, optimisticUserMsg]);

    try {
      const res = await chatService.sendMessage(text, activeConversationId);
      setMessages((prev) => [
        ...prev.filter((m) => m.id !== optimisticId),
        res.user_message,
        res.assistant_message,
      ]);

      if (!activeConversationId) {
        setActiveConversationId(res.conversation_id);
        setSearchParams({ conversation: String(res.conversation_id) });
      }
      await loadConversations();

      if (res.llm_error) {
        setChatError(res.llm_error);
        setLastFailedPrompt(text);
      }
    } catch (err) {
      setMessages((prev) => prev.filter((m) => m.id !== optimisticId));
      const msg = getErrorMessage(err, 'Failed to send message. Please try again.');
      setChatError(msg);
      setLastFailedPrompt(text);
      showToast(msg, 'error');
    } finally {
      setSending(false);
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  return (
    <AppShell
      title="AI Support Chat"
      description="Empathetic, RAG-grounded support powered by Llama 3 and safety-first orchestration."
      headerActions={
        <Button size="sm" variant="secondary" onClick={handleNewConversation}>
          <MessageSquarePlus className="h-4 w-4" />
          <span>New Chat</span>
        </Button>
      }
    >
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 h-[calc(100vh-8.5rem)] min-h-[540px]">
        {/* Conversations Sidebar */}
        <Card className="lg:col-span-3 flex flex-col overflow-hidden" padding="p-3">
          <div className="flex items-center justify-between px-2 py-1.5 mb-2">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-[#5A626A]">
              Conversations
            </h2>
            <button
              onClick={handleNewConversation}
              className="text-xs font-semibold text-[#65558F] hover:underline cursor-pointer"
            >
              + New
            </button>
          </div>

          <div className="flex-1 overflow-y-auto space-y-1.5 pr-1">
            {loadingConvs ? (
              <LoadingSpinner label="Loading chats..." className="py-6" />
            ) : conversations.length === 0 ? (
              <p className="text-xs text-[#5A626A] px-2 py-4 text-center">
                No previous conversations yet. Send a message to begin.
              </p>
            ) : (
              conversations.map((conv) => {
                const selected = conv.id === activeConversationId;
                return (
                  <div
                    key={conv.id}
                    onClick={() => handleSelectConversation(conv.id)}
                    className={`group flex items-start justify-between gap-2 p-2.5 rounded-xl cursor-pointer transition-colors border ${selected
                        ? 'bg-[#F5F3FC] border-[#D7CCE9]'
                        : 'bg-transparent border-transparent hover:bg-[#FAF9F6]'
                      }`}
                  >
                    <div className="min-w-0 flex-1">
                      <p className="text-xs font-semibold text-[#222629] truncate">{conv.title}</p>
                      <p className="text-[11px] text-[#5A626A] truncate mt-0.5">
                        {conv.last_message_preview || 'Empty conversation'}
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={(e) => handleDeleteConversation(e, conv.id)}
                      className="opacity-60 hover:opacity-100 text-[#5A626A] hover:text-rose-600 p-1 rounded"
                      aria-label="Delete conversation"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                );
              })
            )}
          </div>
        </Card>

        {/* Main Chat Area */}
        <Card className="lg:col-span-9 flex flex-col overflow-hidden" padding="p-0">
          {/* Messages */}
          <div className="flex-1 overflow-y-auto p-4 sm:p-6 space-y-4">
            {loadingMessages ? (
              <LoadingSpinner label="Loading conversation..." />
            ) : messages.length === 0 ? (
              <div className="h-full flex items-center justify-center">
                <EmptyState
                  icon={Bot}
                  title="Share whatever is on your mind"
                  description="MindCare AI listens with care, draws from evidence-informed CBT and mindfulness knowledge, and suggests practical next steps. It is not a medical diagnosis tool."
                  action={
                    <div className="flex flex-wrap justify-center gap-2 mt-2">
                      {[
                        'I have been feeling overwhelmed and anxious about work lately.',
                        'I am having trouble sleeping because my thoughts keep racing.',
                        'How can I challenge negative automatic thoughts using CBT?',
                      ].map((starter) => (
                        <button
                          key={starter}
                          type="button"
                          onClick={() => sendMessage(starter)}
                          className="text-xs px-3 py-2 rounded-xl bg-white border border-[#D7CCE9] text-[#4C3E73] hover:bg-[#F5F3FC] transition-colors cursor-pointer text-left max-w-xs"
                        >
                          {starter}
                        </button>
                      ))}
                    </div>
                  }
                />
              </div>
            ) : (
              messages.map((msg) => {
                console.log('Original timestamp:', msg.created_at);
                console.log('IST timestamp:', formatDateTime(msg.created_at));
                if (msg.role === 'safety' || msg.is_safety_triggered) {
                  return (
                    <div key={msg.id} className="my-2">
                      <CrisisSupportPanel
                        conversationId={activeConversationId}
                        message={msg}
                        isLatestSafety={msg.id === latestSafetyMessageId}
                        contacts={emergencyContacts}
                        contactsLoading={loadingContacts}
                        onContactsUpdated={loadEmergencyContacts}
                        onCheckinUpdated={handleSafetyCheckinUpdated}
                      />
                    </div>
                  );
                }

                const isUser = msg.role === 'user';
                return (
                  <div
                    key={msg.id}
                    className={`flex items-start gap-3 ${isUser ? 'justify-end' : 'justify-start'}`}
                  >
                    {!isUser && (
                      <div className="h-8 w-8 rounded-xl bg-[#EAE4F7] text-[#55477B] flex items-center justify-center shrink-0 mt-1">
                        <Bot className="h-4.5 w-4.5" />
                      </div>
                    )}

                    <div
                      className={`max-w-[85%] sm:max-w-[75%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${isUser
                          ? 'bg-[#65558F] text-white rounded-tr-sm shadow-sm'
                          : 'bg-[#FAF9F6] border border-[#E5E1D8] text-[#222629] rounded-tl-sm'
                        }`}
                    >
                      <p className="whitespace-pre-line">{msg.content}</p>
                      {!isUser && <SourceReferences sources={msg.sources} />}
                      {!isUser && <RecommendationCards recommendations={msg.recommendations} />}
                      <div
                        className={`mt-1.5 text-[10px] ${isUser ? 'text-white/75 text-right' : 'text-[#5A626A]'
                          }`}
                      >
                        {new Date(msg.created_at).toLocaleTimeString('en-IN', {
                          timeZone: 'Asia/Kolkata',
                          hour: '2-digit',
                          minute: '2-digit',
                          hour12: true,
                        })}
                        {!isUser && msg.model_used && ` · ${msg.model_used}`}
                      </div>
                    </div>

                    {isUser && (
                      <div className="h-8 w-8 rounded-xl bg-[#DFEAE3] text-[#375345] flex items-center justify-center shrink-0 mt-1">
                        <UserIcon className="h-4.5 w-4.5" />
                      </div>
                    )}
                  </div>
                );
              })
            )}

            {sending && (
              <div className="flex items-center gap-3">
                <div className="h-8 w-8 rounded-xl bg-[#EAE4F7] text-[#55477B] flex items-center justify-center shrink-0">
                  <Bot className="h-4.5 w-4.5" />
                </div>
                <div className="rounded-2xl bg-[#FAF9F6] border border-[#E5E1D8] px-4 py-3 text-xs text-[#5A626A] flex items-center gap-2">
                  <span className="inline-flex gap-1">
                    <span className="h-1.5 w-1.5 rounded-full bg-[#65558F] animate-bounce" />
                    <span className="h-1.5 w-1.5 rounded-full bg-[#65558F] animate-bounce [animation-delay:150ms]" />
                    <span className="h-1.5 w-1.5 rounded-full bg-[#65558F] animate-bounce [animation-delay:300ms]" />
                  </span>
                  <span>MindCare AI is reflecting with Llama 3 &amp; knowledge base...</span>
                </div>
              </div>
            )}

            {chatError && (
              <div className="rounded-xl bg-amber-50 border border-amber-200 px-4 py-3 flex items-center justify-between gap-3 text-xs text-amber-900">
                <div className="flex items-center gap-2">
                  <AlertTriangle className="h-4 w-4 text-amber-700 shrink-0" />
                  <span>{chatError}</span>
                </div>
                {lastFailedPrompt && (
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => sendMessage(lastFailedPrompt)}
                    disabled={sending}
                  >
                    <RefreshCw className="h-3.5 w-3.5" />
                    <span>Retry</span>
                  </Button>
                )}
              </div>
            )}

            <div ref={bottomRef} />
          </div>

          {/* Input Box */}
          <div className="border-t border-[#E5E1D8] bg-white p-3 sm:p-4">
            {hasSafetyActive && (
              <div className="mb-2.5 rounded-xl bg-rose-50/90 border border-rose-200 px-3 py-2 flex flex-wrap items-center justify-between gap-2 text-xs text-rose-900">
                <div className="flex items-center gap-2">
                  <ShieldAlert className="h-3.5 w-3.5 text-rose-700 shrink-0" />
                  <span>
                    Safety-focused support is active. You can continue talking below anytime.
                  </span>
                </div>
                <span className="font-semibold">
                  Tele-MANAS: 14416 · Emergency: 112
                </span>
              </div>
            )}
            <div className="flex items-end gap-2.5">
              <textarea
                rows={2}
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={handleKeyDown}
                placeholder="Write how you are feeling or ask about coping strategies... (Enter to send, Shift+Enter for new line)"
                className="flex-1 resize-none rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2.5 text-sm focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#7B6BA8]/40 focus:border-[#65558F]"
              />
              <Button
                onClick={() => sendMessage()}
                disabled={sending || !input.trim()}
                className="h-[46px] px-4"
                aria-label="Send message"
              >
                <Send className="h-4 w-4" />
                <span className="hidden sm:inline">Send</span>
              </Button>
            </div>
            <p className="mt-1.5 text-[11px] text-[#5A626A]">
              Not for medical emergencies. India helplines: Tele-MANAS <strong>14416</strong> ·
              Emergency <strong>112</strong>.
            </p>
          </div>
        </Card>
      </div>
    </AppShell>
  );
}
