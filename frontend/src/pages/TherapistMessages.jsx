import React, { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { MessageSquare } from 'lucide-react';
import { AppShell } from '../components/layout/AppShell';
import { Badge, Button, Card, EmptyState, LoadingSpinner } from '../components/common/UI';
import { TherapistChatPanel } from '../components/common/TherapistChatPanel';
import { therapistService } from '../services/therapistService';
import { getErrorMessage } from '../services/api';

export default function TherapistMessages() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [patients, setPatients] = useState([]);
  const [activeConnectionId, setActiveConnectionId] = useState(() => {
    const cid = searchParams.get('connection');
    return cid ? Number(cid) : null;
  });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadConversations = async () => {
    setLoading(true);
    setError('');
    try {
      const list = await therapistService.getPatients();
      setPatients(list || []);
      if (list?.length > 0 && !activeConnectionId) {
        setActiveConnectionId(list[0].connection_id);
      }
    } catch (err) {
      setError(getErrorMessage(err, 'Failed to load patient conversations.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadConversations();
  }, []);

  const handleSelect = (cid) => {
    setActiveConnectionId(cid);
    setSearchParams({ connection: String(cid) });
  };

  return (
    <AppShell
      title="Patient Messages"
      description="Secure 1-on-1 conversations with your connected patients."
    >
      {loading ? (
        <LoadingSpinner label="Loading patient conversations..." />
      ) : error ? (
        <Card className="border-rose-200 bg-rose-50/70">
          <p className="text-sm text-rose-800 mb-3">{error}</p>
          <Button variant="outline" size="sm" onClick={loadConversations}>
            Retry
          </Button>
        </Card>
      ) : patients.length === 0 ? (
        <EmptyState
          icon={MessageSquare}
          title="No active patient chats"
          description="Once you accept a patient connection request, your private conversation thread will appear here."
          action={
            <Link to="/therapist/dashboard">
              <Button size="sm">Review Connection Requests</Button>
            </Link>
          }
        />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <Card className="lg:col-span-4 space-y-2" padding="p-3">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-[#5A626A] px-2 py-1">
              Patient Conversations
            </h2>
            <div className="space-y-1.5">
              {patients.map((p) => {
                const selected = p.connection_id === activeConnectionId;
                return (
                  <button
                    key={p.connection_id}
                    type="button"
                    onClick={() => handleSelect(p.connection_id)}
                    className={`w-full text-left p-3 rounded-xl border transition-colors cursor-pointer ${
                      selected
                        ? 'bg-[#F5F3FC] border-[#65558F]'
                        : 'bg-transparent border-transparent hover:bg-[#FAF9F6]'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-sm font-semibold text-[#222629] truncate">
                        {p.patient_name}
                      </span>
                      {p.unread_count > 0 && (
                        <Badge tone="lavender">{p.unread_count}</Badge>
                      )}
                    </div>
                    <p className="text-[11px] text-[#5A626A] truncate mt-0.5">
                      {p.last_message_preview || 'No messages yet'}
                    </p>
                  </button>
                );
              })}
            </div>
          </Card>

          <div className="lg:col-span-8">
            <TherapistChatPanel
              connectionId={activeConnectionId}
              participantLabel={
                patients.find((p) => p.connection_id === activeConnectionId)?.patient_name
              }
              onMessagesLoaded={(cid) => {
                setPatients((prev) =>
                  prev.map((p) =>
                    p.connection_id === cid ? { ...p, unread_count: 0 } : p
                  )
                );
              }}
              onMessageSent={(cid, msg) => {
                setPatients((prev) =>
                  prev.map((p) =>
                    p.connection_id === cid
                      ? {
                          ...p,
                          last_message_preview: msg.content,
                          last_message_at: msg.created_at,
                        }
                      : p
                  )
                );
              }}
            />
          </div>
        </div>
      )}
    </AppShell>
  );
}
