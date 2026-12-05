import React, { useEffect, useState } from 'react';
import {
  CalendarPlus,
  CheckCircle2,
  Clock,
  MessageSquare,
  PhoneCall,
  Search,
  Send,
  ShieldCheck,
  Stethoscope,
  UserPlus,
  X,
} from 'lucide-react';
import { AppShell } from '../components/layout/AppShell';
import { Badge, Button, Card, EmptyState, LoadingSpinner } from '../components/common/UI';
import { therapistService } from '../services/therapistService';
import { useAuth } from '../context/AuthContext';
import { getErrorMessage } from '../services/api';
import { useToast } from '../context/ToastContext';

function VerificationBadge({ status }) {
  if (status === 'verified') return <Badge tone="sage">Verified Professional</Badge>;
  if (status === 'pending_review') return <Badge tone="amber">Verification Pending</Badge>;
  return <Badge tone="neutral">Unverified Profile</Badge>;
}

function AvailabilityBadge({ status }) {
  if (status === 'available') return <Badge tone="sage">Available</Badge>;
  if (status === 'busy') return <Badge tone="amber">Busy</Badge>;
  return <Badge tone="neutral">Offline</Badge>;
}

export default function MyTherapist() {
  const [tab, setTab] = useState('connections'); // connections | discover
  const [connections, setConnections] = useState([]);
  const [therapists, setTherapists] = useState([]);
  const [loading, setLoading] = useState(true);

  // Discovery filters
  const [search, setSearch] = useState('');
  const [specialization, setSpecialization] = useState('');
  const [availability, setAvailability] = useState('all');
  const [verifiedOnly, setVerifiedOnly] = useState(false);

  // Connection request modal
  const [requestTarget, setRequestTarget] = useState(null);
  const [requestForm, setRequestForm] = useState({
    request_note: '',
    share_screening_summary: false,
    share_mood_summary: false,
  });

  // Active Messaging + Appointments panel
  const [activeConn, setActiveConn] = useState(null);
  const [messages, setMessages] = useState([]);
  const [msgInput, setMsgInput] = useState('');
  const [loadingMsgs, setLoadingMsgs] = useState(false);
  const [sendingMsg, setSendingMsg] = useState(false);

  // Appointment Modal
  const [apptConn, setApptConn] = useState(null);
  const [appointments, setAppointments] = useState([]);
  const [apptForm, setApptForm] = useState({
    preferred_datetime: '',
    appointment_type: 'video',
    notes: '',
  });
  const [callingNotice, setCallingNotice] = useState('');

  const { user } = useAuth();
  const { showToast } = useToast();

  const loadData = async () => {
    setLoading(true);
    try {
      const [connList, discList] = await Promise.all([
        therapistService.myConnections(),
        therapistService.discover({
          search: search.trim() || undefined,
          specialization: specialization.trim() || undefined,
          availability: availability !== 'all' ? availability : undefined,
          verified_only: verifiedOnly,
        }),
      ]);
      setConnections(connList || []);
      setTherapists(discList || []);
    } catch (err) {
      showToast(getErrorMessage(err, 'Failed to load therapist data.'), 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [availability, verifiedOnly]);

  const handleSearch = (e) => {
    e.preventDefault();
    loadData();
  };

  const handleRequestSubmit = async (e) => {
    e.preventDefault();
    try {
      await therapistService.requestConnection({
        therapist_id: requestTarget.user_id,
        request_note: requestForm.request_note.trim() || null,
        share_screening_summary: requestForm.share_screening_summary,
        share_mood_summary: requestForm.share_mood_summary,
      });
      showToast(`Connection request sent to ${requestTarget.full_name}.`, 'success');
      setRequestTarget(null);
      setRequestForm({
        request_note: '',
        share_screening_summary: false,
        share_mood_summary: false,
      });
      await loadData();
      setTab('connections');
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not send connection request.'), 'error');
    }
  };

  const handleTogglePermission = async (connId, field, nextVal) => {
    try {
      await therapistService.updatePermissions(connId, { [field]: nextVal });
      showToast('Sharing permission updated.', 'success');
      await loadData();
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not update permission.'), 'error');
    }
  };

  const openChat = async (conn) => {
    setActiveConn(conn);
    setLoadingMsgs(true);
    try {
      const [msgs, appts] = await Promise.all([
        therapistService.getMessages(conn.connection_id),
        therapistService.getConnectionAppointments(conn.connection_id),
      ]);
      setMessages(msgs || []);
      setAppointments(appts || []);
      setConnections((prev) =>
        prev.map((c) =>
          c.connection_id === conn.connection_id ? { ...c, unread_count: 0 } : c
        )
      );
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not load conversation.'), 'error');
    } finally {
      setLoadingMsgs(false);
    }
  };

  const handleSendMessage = async (e) => {
    e.preventDefault();
    if (!msgInput.trim() || !activeConn || sendingMsg) return;
    setSendingMsg(true);
    try {
      const sent = await therapistService.sendMessage(activeConn.connection_id, msgInput.trim());
      setMessages((prev) => [...prev, sent]);
      setMsgInput('');
    } catch (err) {
      showToast(getErrorMessage(err, 'Failed to send message.'), 'error');
    } finally {
      setSendingMsg(false);
    }
  };

  const openAppointments = async (conn) => {
    setApptConn(conn);
    try {
      const list = await therapistService.getConnectionAppointments(conn.connection_id);
      setAppointments(list || []);
    } catch {
      setAppointments([]);
    }
  };

  const handleCreateAppointment = async (e) => {
    e.preventDefault();
    if (!apptConn || !apptForm.preferred_datetime.trim()) return;
    try {
      const created = await therapistService.createAppointment(apptConn.connection_id, {
        preferred_datetime: apptForm.preferred_datetime.trim(),
        appointment_type: apptForm.appointment_type,
        notes: apptForm.notes.trim() || null,
      });
      setAppointments((prev) => [created, ...prev]);
      setApptForm({ preferred_datetime: '', appointment_type: 'video', notes: '' });
      showToast('Appointment request sent to your therapist.', 'success');
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not request appointment.'), 'error');
    }
  };

  const handleCancelAppointment = async (apptId) => {
    try {
      const updated = await therapistService.updateAppointment(apptId, { status: 'cancelled' });
      setAppointments((prev) => prev.map((a) => (a.id === apptId ? updated : a)));
      showToast('Appointment request cancelled.', 'info');
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not cancel appointment.'), 'error');
    }
  };

  const handleCallTherapist = (therapist) => {
    setCallingNotice(
      `Opening your device's dialer for ${therapist.full_name} (${therapist.contact_country_code} ${therapist.contact_phone}). MindCare AI does not monitor or confirm whether a call is answered.`
    );
  };

  return (
    <AppShell
      title="My Therapist"
      description="Connect with verified therapists, message securely, request appointments, or call voluntarily shared contacts."
    >
      <div className="space-y-6">
        {callingNotice && (
          <Card className="border-[#C3D8CB] bg-[#F0F5F2]" padding="p-4">
            <div className="flex items-start justify-between gap-3 text-xs text-[#222629]">
              <div className="flex items-start gap-2">
                <PhoneCall className="h-4 w-4 text-[#446554] shrink-0 mt-0.5" />
                <span>{callingNotice}</span>
              </div>
              <button
                type="button"
                onClick={() => setCallingNotice('')}
                className="text-[#5A626A] hover:text-[#222629] cursor-pointer"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          </Card>
        )}

        {/* Tabs */}
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => setTab('connections')}
            className={`inline-flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-medium border cursor-pointer transition-colors ${
              tab === 'connections'
                ? 'bg-[#65558F] text-white border-[#65558F]'
                : 'bg-white text-[#5A626A] border-[#E5E1D8] hover:bg-[#FAF9F6]'
            }`}
          >
            <Stethoscope className="h-4 w-4" />
            <span>My Connections ({connections.length})</span>
          </button>
          <button
            type="button"
            onClick={() => setTab('discover')}
            className={`inline-flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-medium border cursor-pointer transition-colors ${
              tab === 'discover'
                ? 'bg-[#65558F] text-white border-[#65558F]'
                : 'bg-white text-[#5A626A] border-[#E5E1D8] hover:bg-[#FAF9F6]'
            }`}
          >
            <Search className="h-4 w-4" />
            <span>Discover Therapists ({therapists.length})</span>
          </button>
        </div>

        {loading ? (
          <LoadingSpinner label="Loading therapists and connections..." />
        ) : tab === 'connections' ? (
          connections.length === 0 ? (
            <EmptyState
              icon={Stethoscope}
              title="No therapist connections yet"
              description="Browse registered therapists on MindCare AI and send a connection request when you are ready."
              action={
                <Button onClick={() => setTab('discover')}>
                  <Search className="h-4 w-4" />
                  <span>Discover Therapists</span>
                </Button>
              }
            />
          ) : (
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
              {/* Connections List */}
              <div className="lg:col-span-6 space-y-4">
                {connections.map((conn) => {
                  const t = conn.therapist;
                  const isAccepted = conn.status === 'accepted';
                  const fullPhone =
                    t.contact_visible && t.contact_phone
                      ? `${t.contact_country_code || ''}${t.contact_phone}`.replace(/[\s()-]/g, '')
                      : null;

                  return (
                    <Card key={conn.connection_id} padding="p-5">
                      <div className="flex items-start justify-between gap-3">
                        <div>
                          <div className="flex flex-wrap items-center gap-2">
                            <h3 className="text-base font-semibold text-[#222629]">{t.full_name}</h3>
                            <VerificationBadge status={t.verification_status} />
                            <AvailabilityBadge status={t.availability_status} />
                          </div>
                          {t.qualifications && (
                            <p className="text-xs font-medium text-[#65558F] mt-1">
                              {t.qualifications}
                            </p>
                          )}
                          <p className="text-xs text-[#5A626A] mt-1">
                            Hours: {t.availability_hours || 'Not specified'}
                          </p>
                        </div>

                        <Badge
                          tone={
                            conn.status === 'accepted'
                              ? 'sage'
                              : conn.status === 'pending'
                              ? 'amber'
                              : 'neutral'
                          }
                        >
                          {conn.status.toUpperCase()}
                        </Badge>
                      </div>

                      {t.specializations?.length > 0 && (
                        <div className="flex flex-wrap gap-1.5 mt-3">
                          {t.specializations.map((sp) => (
                            <Badge key={sp} tone="lavender">
                              {sp}
                            </Badge>
                          ))}
                        </div>
                      )}

                      {/* Contact visibility & Call */}
                      <div className="mt-3 p-3 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8] text-xs">
                        {fullPhone ? (
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <div>
                              <span className="text-[#5A626A]">Professional Contact: </span>
                              <strong className="text-[#222629]">
                                {t.contact_country_code} {t.contact_phone}
                              </strong>
                              {t.availability_status === 'offline' && (
                                <p className="text-[11px] text-amber-700 mt-0.5">
                                  Therapist is currently offline ({t.availability_hours}).
                                </p>
                              )}
                            </div>
                            <a
                              href={`tel:${fullPhone}`}
                              onClick={() => handleCallTherapist(t)}
                              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-[#446554] hover:bg-[#375345] text-white font-semibold"
                            >
                              <PhoneCall className="h-3.5 w-3.5" />
                              <span>Call Therapist</span>
                            </a>
                          </div>
                        ) : (
                          <p className="text-[#5A626A]">
                            Professional phone contact is kept private by this therapist.
                          </p>
                        )}
                      </div>

                      {/* Data sharing permissions */}
                      {isAccepted && (
                        <div className="mt-3 pt-3 border-t border-[#E5E1D8] space-y-2">
                          <p className="text-[11px] font-semibold uppercase tracking-wider text-[#5A626A]">
                            Data Sharing Permissions (Emergency contacts &amp; AI chats stay private)
                          </p>
                          <div className="flex flex-wrap gap-3 text-xs">
                            <label className="inline-flex items-center gap-1.5 cursor-pointer">
                              <input
                                type="checkbox"
                                checked={conn.share_screening_summary}
                                onChange={(e) =>
                                  handleTogglePermission(
                                    conn.connection_id,
                                    'share_screening_summary',
                                    e.target.checked
                                  )
                                }
                              />
                              <span>Share Screening Summaries</span>
                            </label>
                            <label className="inline-flex items-center gap-1.5 cursor-pointer">
                              <input
                                type="checkbox"
                                checked={conn.share_mood_summary}
                                onChange={(e) =>
                                  handleTogglePermission(
                                    conn.connection_id,
                                    'share_mood_summary',
                                    e.target.checked
                                  )
                                }
                              />
                              <span>Share Numeric Mood Trends</span>
                            </label>
                          </div>
                        </div>
                      )}

                      {/* Actions */}
                      {isAccepted && (
                        <div className="mt-4 flex flex-wrap gap-2">
                          <Button size="sm" onClick={() => openChat(conn)}>
                            <MessageSquare className="h-3.5 w-3.5" />
                            <span>
                              Message Therapist
                              {conn.unread_count > 0 ? ` (${conn.unread_count} new)` : ''}
                            </span>
                          </Button>
                          <Button
                            size="sm"
                            variant="secondary"
                            onClick={() => openAppointments(conn)}
                          >
                            <CalendarPlus className="h-3.5 w-3.5" />
                            <span>Request Appointment</span>
                          </Button>
                        </div>
                      )}
                    </Card>
                  );
                })}
              </div>

              {/* Secure Therapist Messaging Panel */}
              <div className="lg:col-span-6">
                {activeConn ? (
                  <Card className="flex flex-col h-[560px]" padding="p-0">
                    <div className="px-4 py-3 border-b border-[#E5E1D8] flex items-center justify-between bg-[#F0F5F2]/60 rounded-t-2xl">
                      <div>
                        <div className="flex items-center gap-2">
                          <h3 className="text-sm font-semibold text-[#222629]">
                            {activeConn.therapist.full_name}
                          </h3>
                          <Badge tone="sage">Human Therapist · Not AI</Badge>
                        </div>
                        <p className="text-[11px] text-[#5A626A]">
                          Private end-to-end authorized conversation
                        </p>
                      </div>
                      <button
                        type="button"
                        onClick={() => setActiveConn(null)}
                        className="p-1 text-[#5A626A] hover:text-[#222629] cursor-pointer"
                      >
                        <X className="h-4 w-4" />
                      </button>
                    </div>

                    <div className="flex-1 overflow-y-auto p-4 space-y-3">
                      {loadingMsgs ? (
                        <LoadingSpinner label="Loading messages..." />
                      ) : messages.length === 0 ? (
                        <p className="text-xs text-[#5A626A] text-center py-8">
                          No messages yet. Introduce yourself or share what you would like to
                          discuss.
                        </p>
                      ) : (
                        messages.map((m) => {
                          const mine = m.sender_id === user?.id;
                          return (
                            <div
                              key={m.id}
                              className={`flex flex-col ${mine ? 'items-end' : 'items-start'}`}
                            >
                              <div
                                className={`max-w-[82%] rounded-2xl px-3.5 py-2.5 text-sm ${
                                  mine
                                    ? 'bg-[#65558F] text-white rounded-tr-sm'
                                    : 'bg-[#F0F5F2] border border-[#C3D8CB] text-[#222629] rounded-tl-sm'
                                }`}
                              >
                                {!mine && (
                                  <p className="text-[10px] font-bold uppercase tracking-wide text-[#375345] mb-0.5">
                                    Therapist · {m.sender_name}
                                  </p>
                                )}
                                <p className="whitespace-pre-line">{m.content}</p>
                              </div>
                              <span className="text-[10px] text-[#5A626A] mt-0.5 px-1">
                                {new Date(m.created_at).toLocaleString()}
                              </span>
                            </div>
                          );
                        })
                      )}
                    </div>

                    <form
                      onSubmit={handleSendMessage}
                      className="p-3 border-t border-[#E5E1D8] flex gap-2 bg-white rounded-b-2xl"
                    >
                      <input
                        type="text"
                        value={msgInput}
                        onChange={(e) => setMsgInput(e.target.value)}
                        placeholder="Write a secure message to your therapist..."
                        className="flex-1 rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2 text-sm"
                      />
                      <Button type="submit" disabled={sendingMsg || !msgInput.trim()}>
                        <Send className="h-4 w-4" />
                        <span>Send</span>
                      </Button>
                    </form>
                  </Card>
                ) : (
                  <EmptyState
                    icon={MessageSquare}
                    title="Select a connected therapist to message"
                    description="Therapist messages are strictly separate from AI Support Chat and accessible only to you and your connected therapist."
                  />
                )}
              </div>
            </div>
          )
        ) : (
          /* Discover Therapists Tab */
          <div className="space-y-5">
            <Card padding="p-4">
              <form onSubmit={handleSearch} className="grid grid-cols-1 md:grid-cols-4 gap-3">
                <input
                  type="text"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search by name, bio, or qualification..."
                  className="rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2 text-sm"
                />
                <input
                  type="text"
                  value={specialization}
                  onChange={(e) => setSpecialization(e.target.value)}
                  placeholder="Specialization (e.g., CBT, Anxiety)"
                  className="rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2 text-sm"
                />
                <select
                  value={availability}
                  onChange={(e) => setAvailability(e.target.value)}
                  className="rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3 py-2 text-sm"
                >
                  <option value="all">All Availability</option>
                  <option value="available">Available</option>
                  <option value="busy">Busy</option>
                  <option value="offline">Offline</option>
                </select>
                <div className="flex items-center justify-between gap-2">
                  <label className="inline-flex items-center gap-1.5 text-xs text-[#222629] cursor-pointer">
                    <input
                      type="checkbox"
                      checked={verifiedOnly}
                      onChange={(e) => setVerifiedOnly(e.target.checked)}
                    />
                    <span>Verified Only</span>
                  </label>
                  <Button type="submit" size="sm">
                    Search
                  </Button>
                </div>
              </form>
            </Card>

            {therapists.length === 0 ? (
              <EmptyState
                icon={Stethoscope}
                title="No matching therapists found"
                description="Therapists appear here once real mental health professional accounts register on MindCare AI."
              />
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
                {therapists.map((t) => {
                  const fullPhone =
                    t.contact_visible && t.contact_phone
                      ? `${t.contact_country_code || ''}${t.contact_phone}`.replace(/[\s()-]/g, '')
                      : null;

                  return (
                    <Card key={t.user_id} padding="p-5" className="flex flex-col justify-between gap-4">
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <h3 className="text-base font-semibold text-[#222629]">{t.full_name}</h3>
                          <VerificationBadge status={t.verification_status} />
                          <AvailabilityBadge status={t.availability_status} />
                        </div>
                        {t.qualifications && (
                          <p className="text-xs font-medium text-[#65558F] mt-1">
                            {t.qualifications}
                            {t.years_experience > 0 ? ` · ${t.years_experience} yrs exp` : ''}
                          </p>
                        )}
                        <p className="text-xs text-[#5A626A] mt-1">
                          Languages: {(t.languages || []).join(', ')} · Hours: {t.availability_hours}
                        </p>
                        {t.bio && (
                          <p className="text-xs text-[#222629] mt-2.5 leading-relaxed">{t.bio}</p>
                        )}
                        {t.specializations?.length > 0 && (
                          <div className="flex flex-wrap gap-1.5 mt-3">
                            {t.specializations.map((s) => (
                              <Badge key={s} tone="lavender">
                                {s}
                              </Badge>
                            ))}
                          </div>
                        )}
                      </div>

                      <div className="pt-3 border-t border-[#E5E1D8] flex flex-wrap items-center justify-between gap-2">
                        {t.connection_status === 'accepted' ? (
                          <Badge tone="sage">
                            <CheckCircle2 className="h-3.5 w-3.5" />
                            <span>Connected</span>
                          </Badge>
                        ) : t.connection_status === 'pending' ? (
                          <Badge tone="amber">
                            <Clock className="h-3.5 w-3.5" />
                            <span>Request Pending</span>
                          </Badge>
                        ) : (
                          <Button
                            size="sm"
                            disabled={!t.is_accepting_patients}
                            onClick={() => setRequestTarget(t)}
                          >
                            <UserPlus className="h-3.5 w-3.5" />
                            <span>
                              {t.is_accepting_patients ? 'Request Connection' : 'Not Accepting'}
                            </span>
                          </Button>
                        )}

                        {fullPhone && (
                          <a
                            href={`tel:${fullPhone}`}
                            onClick={() => handleCallTherapist(t)}
                            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-[#F0F5F2] hover:bg-[#DFEAE3] text-[#375345] border border-[#C3D8CB] text-xs font-semibold"
                          >
                            <PhoneCall className="h-3.5 w-3.5" />
                            <span>
                              Call {t.contact_country_code} {t.contact_phone}
                            </span>
                          </a>
                        )}
                      </div>
                    </Card>
                  );
                })}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Request Connection Modal */}
      {requestTarget && (
        <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-[1px] flex items-center justify-center p-4">
          <Card className="max-w-lg w-full">
            <div className="flex items-center justify-between mb-3">
              <h3 className="text-base font-semibold text-[#222629]">
                Connect with {requestTarget.full_name}
              </h3>
              <button
                type="button"
                onClick={() => setRequestTarget(null)}
                className="p-1 text-[#5A626A] cursor-pointer"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <form onSubmit={handleRequestSubmit} className="space-y-4">
              <div>
                <label className="block text-xs font-medium text-[#222629] mb-1">
                  Introduction / Support Goals (Optional)
                </label>
                <textarea
                  rows={3}
                  value={requestForm.request_note}
                  onChange={(e) =>
                    setRequestForm((p) => ({ ...p, request_note: e.target.value }))
                  }
                  placeholder="Briefly share what kind of support you are looking for..."
                  className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] p-3 text-sm"
                />
              </div>

              <div className="space-y-2 p-3 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8] text-xs">
                <p className="font-semibold text-[#222629] flex items-center gap-1.5">
                  <ShieldCheck className="h-4 w-4 text-[#446554]" />
                  <span>Optional Data Sharing Permissions</span>
                </p>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={requestForm.share_screening_summary}
                    onChange={(e) =>
                      setRequestForm((p) => ({
                        ...p,
                        share_screening_summary: e.target.checked,
                      }))
                    }
                  />
                  <span>Allow therapist to view PHQ-9 / GAD-7 screening summaries</span>
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={requestForm.share_mood_summary}
                    onChange={(e) =>
                      setRequestForm((p) => ({ ...p, share_mood_summary: e.target.checked }))
                    }
                  />
                  <span>Allow therapist to view numeric mood trend scores (no journals)</span>
                </label>
              </div>

              <div className="flex justify-end gap-2">
                <Button type="button" variant="outline" onClick={() => setRequestTarget(null)}>
                  Cancel
                </Button>
                <Button type="submit">Send Request</Button>
              </div>
            </form>
          </Card>
        </div>
      )}

      {/* Request Appointment Modal */}
      {apptConn && (
        <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-[1px] flex items-center justify-center p-4">
          <Card className="max-w-lg w-full max-h-[85vh] overflow-y-auto">
            <div className="flex items-center justify-between mb-3">
              <h3 className="text-base font-semibold text-[#222629]">
                Appointments with {apptConn.therapist.full_name}
              </h3>
              <button
                type="button"
                onClick={() => setApptConn(null)}
                className="p-1 text-[#5A626A] cursor-pointer"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={handleCreateAppointment} className="space-y-3 mb-5">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium text-[#222629] mb-1">
                    Preferred Date &amp; Time *
                  </label>
                  <input
                    type="text"
                    required
                    value={apptForm.preferred_datetime}
                    onChange={(e) =>
                      setApptForm((p) => ({ ...p, preferred_datetime: e.target.value }))
                    }
                    placeholder="e.g., Dec 10, 4:00 PM IST"
                    className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-[#222629] mb-1">
                    Session Format
                  </label>
                  <select
                    value={apptForm.appointment_type}
                    onChange={(e) =>
                      setApptForm((p) => ({ ...p, appointment_type: e.target.value }))
                    }
                    className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3 py-2 text-sm"
                  >
                    <option value="video">Video Session</option>
                    <option value="phone">Phone Call</option>
                    <option value="in_person">In-Person</option>
                  </select>
                </div>
              </div>
              <textarea
                rows={2}
                value={apptForm.notes}
                onChange={(e) => setApptForm((p) => ({ ...p, notes: e.target.value }))}
                placeholder="Optional note or agenda..."
                className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] p-2.5 text-sm"
              />
              <Button type="submit" size="sm">
                Submit Appointment Request
              </Button>
            </form>

            <div className="space-y-2 border-t border-[#E5E1D8] pt-3">
              <p className="text-xs font-semibold text-[#5A626A] uppercase tracking-wider">
                Existing Requests ({appointments.length})
              </p>
              {appointments.map((a) => (
                <div
                  key={a.id}
                  className="p-3 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8] text-xs flex items-start justify-between gap-2"
                >
                  <div>
                    <p className="font-semibold text-[#222629]">
                      {a.preferred_datetime} ({a.appointment_type})
                    </p>
                    {a.notes && <p className="text-[#5A626A] mt-0.5">{a.notes}</p>}
                    {a.therapist_response_note && (
                      <p className="text-[#375345] mt-1 font-medium">
                        Therapist note: {a.therapist_response_note}
                      </p>
                    )}
                  </div>
                  <div className="flex flex-col items-end gap-1">
                    <Badge
                      tone={
                        a.status === 'confirmed'
                          ? 'sage'
                          : a.status === 'requested'
                          ? 'amber'
                          : 'neutral'
                      }
                    >
                      {a.status}
                    </Badge>
                    {a.status === 'requested' && (
                      <button
                        type="button"
                        onClick={() => handleCancelAppointment(a.id)}
                        className="text-[11px] text-rose-700 hover:underline cursor-pointer"
                      >
                        Cancel
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </Card>
        </div>
      )}
    </AppShell>
  );
}
