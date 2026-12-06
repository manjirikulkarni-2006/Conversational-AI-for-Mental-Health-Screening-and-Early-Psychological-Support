import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  CalendarDays,
  CheckCircle2,
  Clock,
  HeartHandshake,
  Lock,
  MessageSquare,
  PhoneCall,
  Send,
  ShieldCheck,
  Stethoscope,
  XCircle,
} from 'lucide-react';
import { AppShell } from '../components/layout/AppShell';
import { Badge, Button, Card, EmptyState, LoadingSpinner } from '../components/common/UI';
import { TherapistChatPanel } from '../components/common/TherapistChatPanel';
import { therapistService } from '../services/therapistService';
import { getErrorMessage } from '../services/api';
import { useToast } from '../context/ToastContext';
import { formatDate } from '../utils/dateTime';
function VerificationBadge({ status }) {
  if (status === 'verified') {
    return (
      <Badge tone="sage">
        <ShieldCheck className="h-3 w-3" />
        <span>Verified Therapist</span>
      </Badge>
    );
  }
  if (status === 'rejected') {
    return <Badge tone="rose">Verification Declined</Badge>;
  }
  return (
    <Badge tone="amber">
      <Clock className="h-3 w-3" />
      <span>Verification </span>
    </Badge>
  );
}

export default function MyTherapist() {
  const [directory, setDirectory] = useState([]);
  const [connections, setConnections] = useState([]);
  const [activeChatConnectionId, setActiveChatConnectionId] = useState(null);
  const [requestNotes, setRequestNotes] = useState({});
  const [requestShareReport, setRequestShareReport] = useState({});
  const [requestingId, setRequestingId] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const { showToast } = useToast();

  const loadData = async () => {
    setLoading(true);
    setError('');
    try {
      const [dirData, connData] = await Promise.all([
        therapistService.listDirectory(),
        therapistService.getMyConnections(),
      ]);
      setDirectory(dirData || []);
      setConnections(connData || []);

      const accepted = (connData || []).filter((c) => c.status === 'accepted');
      if (accepted.length > 0 && !activeChatConnectionId) {
        setActiveChatConnectionId(accepted[0].connection_id);
      }
    } catch (err) {
      setError(getErrorMessage(err, 'Could not load therapist directory and connections.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleRequestConnection = async (therapistId) => {
    setRequestingId(therapistId);
    try {
      await therapistService.requestConnection(
        therapistId,
        requestNotes[therapistId] || '',
        Boolean(requestShareReport[therapistId])
      );
      showToast('Connection request sent to therapist.', 'success');
      await loadData();
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not send connection request.'), 'error');
    } finally {
      setRequestingId(null);
    }
  };

  const handleToggleConsent = async (conn, field, nextVal) => {
    try {
      const updated = await therapistService.updateSharingConsent(conn.connection_id, {
        [field]: nextVal,
      });
      setConnections((prev) =>
        prev.map((c) =>
          c.connection_id === conn.connection_id
            ? {
                ...c,
                share_assessments: updated.share_assessments,
                share_mood_summary: updated.share_mood_summary,
                share_full_report: updated.share_full_report,
              }
            : c
        )
      );
      showToast('Therapist sharing consent updated.', 'success');
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not update sharing preference.'), 'error');
    }
  };

  const acceptedConnections = connections.filter((c) => c.status === 'accepted');
  const otherConnections = connections.filter((c) => c.status !== 'accepted');

  return (
    <AppShell
      title="My Therapist"
      description="Connect with registered therapists, manage sharing consent, and message directly."
    >
      {loading ? (
        <LoadingSpinner label="Loading therapist information..." />
      ) : error ? (
        <Card className="border-rose-200 bg-rose-50/70">
          <p className="text-sm text-rose-800 mb-3">{error}</p>
          <Button variant="outline" size="sm" onClick={loadData}>
            Retry
          </Button>
        </Card>
      ) : (
        <div className="space-y-8">
          {/* Connected Therapists + Direct Messaging */}
          {acceptedConnections.length > 0 && (
            <div className="space-y-5">
              <div className="flex items-center justify-between gap-2">
                <h2 className="text-lg font-semibold text-[#222629]">Connected Therapist</h2>
                <Badge tone="sage">
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  <span>{acceptedConnections.length} Active Connection</span>
                </Badge>
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
                <div className="lg:col-span-5 space-y-4">
                  {acceptedConnections.map((conn) => {
                    const t = conn.therapist;
                    const isSelected = activeChatConnectionId === conn.connection_id;
                    return (
                      <Card
                        key={conn.connection_id}
                        className={`space-y-4 ${
                          isSelected ? 'border-[#65558F] ring-2 ring-[#65558F]/15' : ''
                        }`}
                      >
                        <div className="flex items-start justify-between gap-3">
                          <div>
                            <h3 className="text-base font-semibold text-[#222629]">{t.full_name}</h3>
                            <p className="text-xs text-[#65558F] font-medium mt-0.5">
                              {t.qualifications || 'Registered Therapist'}
                            </p>
                          </div>
                          <VerificationBadge status={t.verification_status} />
                        </div>

                        {t.specializations?.length > 0 && (
                          <div className="flex flex-wrap gap-1.5">
                            {t.specializations.map((sp) => (
                              <Badge key={sp} tone="lavender">
                                {sp}
                              </Badge>
                            ))}
                          </div>
                        )}

                        {t.professional_description && (
                          <p className="text-xs text-[#5A626A] leading-relaxed">
                            {t.professional_description}
                          </p>
                        )}

                        {t.availability && (
                          <p className="text-xs text-[#222629] bg-[#FAF9F6] px-3 py-2 rounded-xl border border-[#E5E1D8]">
                            <strong>Availability:</strong> {t.availability}
                          </p>
                        )}

                        {/* Action buttons */}
                        <div className="flex flex-wrap gap-2 pt-1">
                          <Button
                            size="sm"
                            variant={isSelected ? 'primary' : 'secondary'}
                            onClick={() => setActiveChatConnectionId(conn.connection_id)}
                          >
                            <MessageSquare className="h-3.5 w-3.5" />
                            <span>Message Therapist</span>
                            {conn.unread_count > 0 && (
                              <span className="ml-1 px-1.5 py-0.2 rounded-full bg-white text-[#65558F] text-[10px] font-bold">
                                {conn.unread_count}
                              </span>
                            )}
                          </Button>

                          {t.share_contact_number && t.professional_phone ? (
                            <a
                              href={`tel:${t.professional_phone}`}
                              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-[#446554] hover:bg-[#375345] text-white text-xs font-medium transition-colors"
                            >
                              <PhoneCall className="h-3.5 w-3.5" />
                              <span>Call Therapist ({t.professional_phone})</span>
                            </a>
                          ) : (
                            <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8] text-[11px] text-[#5A626A]">
                              <Lock className="h-3 w-3" />
                              <span>Contact number private</span>
                            </span>
                          )}
                        </div>

                        {/* Appointment Slot Booking Shortcut */}
                        <div className="rounded-xl bg-[#F0F5F2]/70 border border-[#C3D8CB] p-3 flex flex-wrap items-center justify-between gap-2 text-xs text-[#222629]">
                          <span className="flex items-center gap-2">
                            <CalendarDays className="h-4 w-4 text-[#446554] shrink-0" />
                            <span>Schedule or manage an appointment slot with {t.full_name}.</span>
                          </span>
                          <Link to={`/appointments?therapist=${t.therapist_id}`}>
                            <Button size="sm" variant="sage">
                              <CalendarDays className="h-3.5 w-3.5" />
                              <span>Book Slot</span>
                            </Button>
                          </Link>
                        </div>

                        {/* Explicit Patient Consent Controls */}
                        <div className="pt-3 border-t border-[#E5E1D8] space-y-2.5">
                          <p className="text-xs font-semibold text-[#222629]">
                            Record Sharing Consent (Optional)
                          </p>
                          <p className="text-[11px] text-[#5A626A]">
                            Private AI chat logs and emergency contacts are never shared with
                            therapists.
                          </p>

                          <div className="flex items-center justify-between gap-2 text-xs">
                            <span className="text-[#222629]">
                              Share PHQ-9 / GAD-7 screening summaries
                            </span>
                            <button
                              type="button"
                              onClick={() =>
                                handleToggleConsent(
                                  conn,
                                  'share_assessments',
                                  !conn.share_assessments
                                )
                              }
                              className={`px-2.5 py-1 rounded-full text-[11px] font-semibold cursor-pointer ${
                                conn.share_assessments
                                  ? 'bg-[#446554] text-white'
                                  : 'bg-[#E5E1D8] text-[#4C535A]'
                              }`}
                            >
                              {conn.share_assessments ? 'Shared' : 'Private'}
                            </button>
                          </div>

                          <div className="flex items-center justify-between gap-2 text-xs">
                            <span className="text-[#222629]">Share recent mood summary</span>
                            <button
                              type="button"
                              onClick={() =>
                                handleToggleConsent(
                                  conn,
                                  'share_mood_summary',
                                  !conn.share_mood_summary
                                )
                              }
                              className={`px-2.5 py-1 rounded-full text-[11px] font-semibold cursor-pointer ${
                                conn.share_mood_summary
                                  ? 'bg-[#446554] text-white'
                                  : 'bg-[#E5E1D8] text-[#4C535A]'
                              }`}
                            >
                              {conn.share_mood_summary ? 'Shared' : 'Private'}
                            </button>
                          </div>

                          <div className="flex items-center justify-between gap-2 text-xs">
                            <span className="text-[#222629]">
                              Share full Mental Health Screening Report &amp; PDF
                            </span>
                            <button
                              type="button"
                              onClick={() =>
                                handleToggleConsent(
                                  conn,
                                  'share_full_report',
                                  !conn.share_full_report
                                )
                              }
                              className={`px-2.5 py-1 rounded-full text-[11px] font-semibold cursor-pointer ${
                                conn.share_full_report
                                  ? 'bg-[#65558F] text-white'
                                  : 'bg-[#E5E1D8] text-[#4C535A]'
                              }`}
                            >
                              {conn.share_full_report ? 'Shared' : 'Private'}
                            </button>
                          </div>
                        </div>
                      </Card>
                    );
                  })}
                </div>

                <div className="lg:col-span-7">
                  <TherapistChatPanel
                    connectionId={activeChatConnectionId}
                    participantLabel={
                      acceptedConnections.find(
                        (c) => c.connection_id === activeChatConnectionId
                      )?.therapist?.full_name
                    }
                    onMessagesLoaded={(cid) => {
                      setConnections((prev) =>
                        prev.map((c) =>
                          c.connection_id === cid ? { ...c, unread_count: 0 } : c
                        )
                      );
                    }}
                  />
                </div>
              </div>
            </div>
          )}

          {/* Pending / Rejected Connection Requests */}
          {otherConnections.length > 0 && (
            <div className="space-y-3">
              <h2 className="text-base font-semibold text-[#222629]">Connection Requests</h2>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {otherConnections.map((conn) => (
                  <Card key={conn.connection_id} padding="p-4">
                    <div className="flex items-start justify-between gap-3">
                      <div>
                        <p className="text-sm font-semibold text-[#222629]">
                          {conn.therapist.full_name}
                        </p>
                        <p className="text-xs text-[#5A626A]">{conn.therapist.qualifications}</p>
                      </div>
                      {conn.status === 'pending' ? (
                        <Badge tone="amber">
                          <Clock className="h-3 w-3" />
                          <span>Pending</span>
                        </Badge>
                      ) : (
                        <Badge tone="rose">
                          <XCircle className="h-3 w-3" />
                          <span>Declined</span>
                        </Badge>
                      )}
                    </div>
                    {conn.request_note && (
                      <p className="mt-2 text-xs text-[#5A626A]">
                        <strong>Your note:</strong> {conn.request_note}
                      </p>
                    )}
                    {conn.response_note && (
                      <p className="mt-1 text-xs text-[#222629]">
                        <strong>Therapist response:</strong> {conn.response_note}
                      </p>
                    )}
                    <p className="mt-2 text-[11px] text-[#5A626A]">
                      Requested {formatDate(conn.requested_at)}
                    </p>
                  </Card>
                ))}
              </div>
            </div>
          )}

          {/* Registered Therapist Directory */}
          <div className="space-y-4">
            <div>
              <h2 className="text-lg font-semibold text-[#222629]">
                Registered Therapists Directory
              </h2>
              <p className="text-xs text-[#5A626A]">
                Real therapist accounts registered on MindCare AI who are accepting new patient
                connections.
              </p>
            </div>

            {directory.length === 0 ? (
              <EmptyState
                icon={Stethoscope}
                title="No therapists registered yet"
                description="No therapist profiles are currently published. When registered therapists complete their profile and accept patients, they will appear here."
              />
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
                {directory.map((t) => {
                  const status = t.connection_status;
                  return (
                    <Card key={t.therapist_id} className="flex flex-col justify-between space-y-4">
                      <div className="space-y-3">
                        <div className="flex items-start justify-between gap-3">
                          <div>
                            <h3 className="text-base font-semibold text-[#222629]">{t.full_name}</h3>
                            <p className="text-xs font-medium text-[#65558F] mt-0.5">
                              {t.qualifications}
                            </p>
                          </div>
                          <VerificationBadge status={t.verification_status} />
                        </div>

                        {t.specializations?.length > 0 && (
                          <div className="flex flex-wrap gap-1.5">
                            {t.specializations.map((sp) => (
                              <Badge key={sp} tone="lavender">
                                {sp}
                              </Badge>
                            ))}
                          </div>
                        )}

                        <p className="text-xs text-[#5A626A] leading-relaxed">
                          {t.professional_description}
                        </p>

                        <div className="space-y-1 text-xs text-[#5A626A]">
                          {t.availability && (
                            <p>
                              <strong className="text-[#222629]">Availability:</strong>{' '}
                              {t.availability}
                            </p>
                          )}
                          <p>
                            <strong className="text-[#222629]">Direct Contact:</strong>{' '}
                            {t.share_contact_number && t.professional_phone
                              ? t.professional_phone
                              : 'Kept private until shared by therapist'}
                          </p>
                        </div>
                      </div>

                      <div className="pt-3 border-t border-[#E5E1D8]">
                        {status === 'accepted' ? (
                          <div className="flex items-center justify-between gap-2">
                            <Badge tone="sage">Connected</Badge>
                            <Button
                              size="sm"
                              variant="secondary"
                              onClick={() => setActiveChatConnectionId(t.connection_id)}
                            >
                              <MessageSquare className="h-3.5 w-3.5" />
                              <span>Open Chat</span>
                            </Button>
                          </div>
                        ) : status === 'pending' ? (
                          <Badge tone="amber">Connection Request Pending</Badge>
                        ) : status === 'rejected' ? (
                          <Badge tone="rose">Request Declined</Badge>
                        ) : (
                          <div className="space-y-2.5">
                            <input
                              type="text"
                              value={requestNotes[t.therapist_id] || ''}
                              onChange={(e) =>
                                setRequestNotes((p) => ({
                                  ...p,
                                  [t.therapist_id]: e.target.value,
                                }))
                              }
                              placeholder="Optional short note about what support you're looking for"
                              className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3 py-2 text-xs"
                            />
                            <label className="flex items-start gap-2 text-[11px] text-[#5A626A] cursor-pointer">
                              <input
                                type="checkbox"
                                checked={Boolean(requestShareReport[t.therapist_id])}
                                onChange={(e) =>
                                  setRequestShareReport((p) => ({
                                    ...p,
                                    [t.therapist_id]: e.target.checked,
                                  }))
                                }
                                className="mt-0.5 rounded border-[#D7CCE9] text-[#65558F]"
                              />
                              <span>
                                Authorize sharing my automated Mental Health Screening Report &amp;
                                PDF once connected
                              </span>
                            </label>
                            <Button
                              size="sm"
                              disabled={requestingId === t.therapist_id}
                              onClick={() => handleRequestConnection(t.therapist_id)}
                            >
                              <Send className="h-3.5 w-3.5" />
                              <span>
                                {requestingId === t.therapist_id
                                  ? 'Sending Request...'
                                  : 'Request Connection'}
                              </span>
                            </Button>
                          </div>
                        )}
                      </div>
                    </Card>
                  );
                })}
              </div>
            )}
          </div>
        </div>
      )}
    </AppShell>
  );
}
