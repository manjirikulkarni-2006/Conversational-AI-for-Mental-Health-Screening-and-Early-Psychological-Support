import React, { useEffect, useRef, useState } from 'react';
import {
  AlertTriangle,
  Check,
  CheckCheck,
  Clock,
  MessageSquare,
  RefreshCw,
  Send,
  ShieldAlert,
  Stethoscope,
  User as UserIcon,
} from 'lucide-react';
import { Badge, Button, Card, EmptyState, LoadingSpinner } from './UI';
import { therapistService } from '../../services/therapistService';
import { getErrorMessage } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';

export function TherapistChatPanel({
  connectionId,
  participantLabel,
  onMessagesLoaded,
  onMessageSent,
}) {
  const [messages, setMessages] = useState([]);
  const [disclaimer, setDisclaimer] = useState('');
  const [otherParticipant, setOtherParticipant] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);

  const bottomRef = useRef(null);
  const { user } = useAuth();
  const { showToast } = useToast();

  const loadMessages = async () => {
    if (!connectionId) return;
    setLoading(true);
    setError('');
    try {
      const data = await therapistService.getMessages(connectionId);
      setMessages(data.messages || []);
      setDisclaimer(data.disclaimer || '');
      setOtherParticipant(data.other_participant || null);
      if (onMessagesLoaded) onMessagesLoaded(connectionId);
    } catch (err) {
      setError(getErrorMessage(err, 'Failed to load messages.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadMessages();
  }, [connectionId]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const handleSend = async () => {
    const text = input.trim();
    if (!text || sending || !connectionId) return;
    setSending(true);
    try {
      const created = await therapistService.sendMessage(connectionId, text);
      setMessages((prev) => [...prev, created]);
      setInput('');
      if (onMessageSent) onMessageSent(connectionId, created);
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not send message.'), 'error');
    } finally {
      setSending(false);
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  if (!connectionId) {
    return (
      <EmptyState
        icon={MessageSquare}
        title="Select a conversation"
        description="Choose an accepted connection to view persistent message history and send messages."
      />
    );
  }

  return (
    <Card className="flex flex-col h-[540px] overflow-hidden" padding="p-0">
      {/* Distinct Human Chat Header */}
      <div className="px-4 py-3 border-b border-[#E5E1D8] bg-[#F5F3FC]/70 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <div className="h-8 w-8 rounded-xl bg-[#65558F] text-white flex items-center justify-center shrink-0">
            {otherParticipant?.role === 'therapist' ? (
              <Stethoscope className="h-4 w-4" />
            ) : (
              <UserIcon className="h-4 w-4" />
            )}
          </div>
          <div>
            <div className="flex items-center gap-2">
              <p className="text-sm font-semibold text-[#222629]">
                {otherParticipant?.full_name || participantLabel || 'Conversation'}
              </p>
              <Badge tone="sage">Direct Human Chat (Not AI)</Badge>
            </div>
            <p className="text-[11px] text-[#5A626A]">
              Private 1-on-1 conversation between connected participants
            </p>
          </div>
        </div>
        <Button size="sm" variant="outline" onClick={loadMessages} disabled={loading}>
          <RefreshCw className="h-3.5 w-3.5" />
          <span>Refresh</span>
        </Button>
      </div>

      {/* Non-emergency Notice */}
      <div className="px-4 py-2 bg-amber-50/80 border-b border-amber-200/70 flex items-center gap-2 text-[11px] text-amber-900">
        <ShieldAlert className="h-3.5 w-3.5 text-amber-700 shrink-0" />
        <span>
          {disclaimer ||
            'Therapists are not continuously available or monitoring emergencies. In immediate crisis, call Tele-MANAS (14416) or Emergency Services (112).'}
        </span>
      </div>

      {/* Message List */}
      <div className="flex-1 overflow-y-auto p-4 space-y-3 bg-[#FAF9F6]/50">
        {loading ? (
          <LoadingSpinner label="Loading message history..." />
        ) : error ? (
          <div className="rounded-xl bg-rose-50 border border-rose-200 p-4 text-xs text-rose-800 space-y-2">
            <div className="flex items-center gap-2 font-semibold">
              <AlertTriangle className="h-4 w-4" />
              <span>{error}</span>
            </div>
            <Button size="sm" variant="outline" onClick={loadMessages}>
              Retry
            </Button>
          </div>
        ) : messages.length === 0 ? (
          <div className="h-full flex items-center justify-center">
            <EmptyState
              icon={MessageSquare}
              title="No messages yet"
              description="Send your first message to begin this private conversation."
            />
          </div>
        ) : (
          messages.map((msg) => {
            const isMine = msg.sender_id === user?.id;
            return (
              <div
                key={msg.id}
                className={`flex flex-col ${isMine ? 'items-end' : 'items-start'}`}
              >
                <div
                  className={`max-w-[85%] sm:max-w-[75%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed ${
                    isMine
                      ? 'bg-[#65558F] text-white rounded-tr-sm shadow-sm'
                      : 'bg-white border border-[#E5E1D8] text-[#222629] rounded-tl-sm'
                  }`}
                >
                  <p className="text-[11px] font-semibold opacity-80 mb-0.5">
                    {isMine ? 'You' : msg.sender_name}
                  </p>
                  <p className="whitespace-pre-line">{msg.content}</p>
                  <div
                    className={`mt-1.5 flex items-center gap-1.5 text-[10px] ${
                      isMine ? 'justify-end text-white/80' : 'text-[#5A626A]'
                    }`}
                  >
                    <Clock className="h-2.5 w-2.5" />
                    <span>
                      {new Date(msg.created_at).toLocaleString([], {
                        month: 'short',
                        day: 'numeric',
                        hour: '2-digit',
                        minute: '2-digit',
                      })}
                    </span>
                    {isMine &&
                      (msg.is_read ? (
                        <span className="inline-flex items-center gap-0.5">
                          <CheckCheck className="h-3 w-3" /> Read
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-0.5">
                          <Check className="h-3 w-3" /> Sent
                        </span>
                      ))}
                  </div>
                </div>
              </div>
            );
          })
        )}
        <div ref={bottomRef} />
      </div>

      {/* Composer */}
      <div className="border-t border-[#E5E1D8] bg-white p-3">
        <div className="flex items-end gap-2">
          <textarea
            rows={2}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Write a message... (Enter to send, Shift+Enter for new line)"
            className="flex-1 resize-none rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2 text-sm focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#7B6BA8]/40 focus:border-[#65558F]"
          />
          <Button
            onClick={handleSend}
            disabled={sending || !input.trim()}
            className="h-[46px] px-4"
            aria-label="Send therapist message"
          >
            <Send className="h-4 w-4" />
            <span className="hidden sm:inline">Send</span>
          </Button>
        </div>
      </div>
    </Card>
  );
}
