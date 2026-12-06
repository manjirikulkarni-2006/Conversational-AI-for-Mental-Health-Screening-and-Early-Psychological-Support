import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  CalendarX2,
  Check,
  Clock,
  FileCheck2,
  MessageSquare,
  ShieldCheck,
  UserPlus,
  Users,
  X,
} from 'lucide-react';
import { AppShell } from '../components/layout/AppShell';
import { Badge, Button, Card, EmptyState, LoadingSpinner } from '../components/common/UI';
import { therapistService } from '../services/therapistService';
import { getErrorMessage } from '../services/api';
import { useToast } from '../context/ToastContext';
import { formatDateTime } from '../utils/dateTime';

export default function TherapistDashboard() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [respondingId, setRespondingId] = useState(null);
  const [notes, setNotes] = useState({});

  const { showToast } = useToast();

  const loadDashboard = async () => {
    setLoading(true);
    setError('');
    try {
      const res = await therapistService.getDashboard();
      setData(res);
    } catch (err) {
      setError(getErrorMessage(err, 'Failed to load therapist dashboard.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDashboard();
  }, []);

  const handleRespond = async (connectionId, action) => {
    setRespondingId(connectionId);
    try {
      await therapistService.respondToRequest(connectionId, action, notes[connectionId] || '');
      showToast(
        action === 'accept'
          ? 'Patient connection accepted.'
          : 'Connection request declined.',
        action === 'accept' ? 'success' : 'info'
      );
      await loadDashboard();
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not respond to connection request.'), 'error');
    } finally {
      setRespondingId(null);
    }
  };

  return (
    <AppShell
      title="Therapist Dashboard"
      description="Manage patient connection requests, messages, and shared well-being summaries."
      headerActions={
        <Link to="/therapist/messages">
          <Button size="sm">
            <MessageSquare className="h-4 w-4" />
            <span>Open Messages</span>
          </Button>
        </Link>
      }
    >
      {loading ? (
        <LoadingSpinner label="Loading therapist overview..." />
      ) : error ? (
        <Card className="border-rose-200 bg-rose-50/70">
          <p className="text-sm text-rose-800 mb-3">{error}</p>
          <Button variant="outline" size="sm" onClick={loadDashboard}>
            Retry
          </Button>
        </Card>
      ) : (
        <div className="space-y-6">
          {/* Welcome / Profile Status */}
          <Card className="bg-gradient-to-r from-[#F0F5F2] via-white to-[#F5F3FC] border-[#C3D8CB]">
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
              <div className="space-y-1.5">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone="sage">Therapist Portal</Badge>
                  {data.therapist.verification_status === 'verified' ? (
                    <Badge tone="sage">
                      <ShieldCheck className="h-3 w-3" />
                      <span>Verified</span>
                    </Badge>
                  ) : (
                    <Badge tone="amber">
                      <Clock className="h-3 w-3" />
                      <span>
                        {data.therapist.verification_status === 'rejected'
                          ? 'Verification Declined'
                          : 'Verification Pending'}
                      </span>
                    </Badge>
                  )}
                </div>
                <h2 className="text-2xl font-bold text-[#222629]">
                  Welcome, {data.therapist.full_name}
                </h2>
                <p className="text-sm text-[#5A626A] max-w-2xl">
                  {data.therapist.profile_complete
                    ? 'Your professional profile is active in the therapist directory. Patient records remain private unless explicitly shared.'
                    : 'Complete your Professional Profile (qualifications and description) so users can discover you in the therapist directory.'}
                </p>
              </div>
              <div className="flex flex-wrap gap-2 shrink-0">
                <Link to="/therapist/patients">
                  <Button variant="sage" size="sm">
                    <Users className="h-4 w-4" />
                    <span>My Patients</span>
                  </Button>
                </Link>
                <Link to="/therapist/profile">
                  <Button variant="outline" size="sm">
                    Edit Professional Profile
                  </Button>
                </Link>
              </div>
            </div>
          </Card>

          {/* Overview Metrics */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <Card>
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs font-semibold uppercase tracking-wider text-[#5A626A]">
                  Connected Patients
                </span>
                <Users className="h-4 w-4 text-[#446554]" />
              </div>
              <p className="text-3xl font-bold text-[#222629]">
                {data.overview.connected_patients_count}
              </p>
              <Link
                to="/therapist/patients"
                className="inline-flex items-center gap-1 text-xs font-semibold text-[#446554] hover:underline mt-2"
              >
                <span>View patients</span>
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </Card>

            <Card>
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs font-semibold uppercase tracking-wider text-[#5A626A]">
                  Pending Requests
                </span>
                <UserPlus className="h-4 w-4 text-[#65558F]" />
              </div>
              <p className="text-3xl font-bold text-[#222629]">
                {data.overview.pending_requests_count}
              </p>
              <p className="text-xs text-[#5A626A] mt-2">Awaiting your review</p>
            </Card>

            <Card>
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs font-semibold uppercase tracking-wider text-[#5A626A]">
                  Unread Messages
                </span>
                <MessageSquare className="h-4 w-4 text-[#65558F]" />
              </div>
              <p className="text-3xl font-bold text-[#222629]">
                {data.overview.unread_messages_count}
              </p>
              <Link
                to="/therapist/messages"
                className="inline-flex items-center gap-1 text-xs font-semibold text-[#65558F] hover:underline mt-2"
              >
                <span>Open inbox</span>
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </Card>

            <Card>
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs font-semibold uppercase tracking-wider text-[#5A626A]">
                  Shared Reports
                </span>
                <FileCheck2 className="h-4 w-4 text-[#446554]" />
              </div>
              <p className="text-3xl font-bold text-[#222629]">
                {data.overview.shared_reports_count}
              </p>
              <p className="text-xs text-[#5A626A] mt-2">Patients with active sharing consent</p>
            </Card>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Pending Connection Requests */}
            <Card className="lg:col-span-2">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h3 className="text-base font-semibold text-[#222629]">
                    Pending Connection Requests
                  </h3>
                  <p className="text-xs text-[#5A626A]">
                    Accepting enables secure 1-on-1 messaging. Patient screenings remain private
                    unless shared by the patient.
                  </p>
                </div>
                <Badge tone="lavender">{data.pending_requests.length} pending</Badge>
              </div>

              {data.pending_requests.length === 0 ? (
                <EmptyState
                  icon={UserPlus}
                  title="No pending connection requests"
                  description="New connection requests from MindCare AI users will appear here for your review."
                />
              ) : (
                <div className="space-y-3">
                  {data.pending_requests.map((req) => (
                    <div
                      key={req.connection_id}
                      className="p-4 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8] space-y-3"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div>
                          <p className="text-sm font-semibold text-[#222629]">{req.patient_name}</p>
                          <p className="text-[11px] text-[#5A626A]">
                            Requested {formatDateTime(req.requested_at)}
                          </p>
                        </div>
                        <Badge tone="amber">Pending</Badge>
                      </div>

                      {req.request_note && (
                        <p className="text-xs text-[#222629] bg-white p-3 rounded-lg border border-[#E5E1D8]">
                          &ldquo;{req.request_note}&rdquo;
                        </p>
                      )}

                      <input
                        type="text"
                        value={notes[req.connection_id] || ''}
                        onChange={(e) =>
                          setNotes((p) => ({ ...p, [req.connection_id]: e.target.value }))
                        }
                        placeholder="Optional response note (e.g., Welcome, feel free to message me)"
                        className="w-full rounded-xl border border-[#E5E1D8] bg-white px-3 py-2 text-xs"
                      />

                      <div className="flex flex-wrap gap-2">
                        <Button
                          size="sm"
                          variant="sage"
                          disabled={respondingId === req.connection_id}
                          onClick={() => handleRespond(req.connection_id, 'accept')}
                        >
                          <Check className="h-3.5 w-3.5" />
                          <span>Accept Connection</span>
                        </Button>
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={respondingId === req.connection_id}
                          onClick={() => handleRespond(req.connection_id, 'reject')}
                        >
                          <X className="h-3.5 w-3.5" />
                          <span>Decline</span>
                        </Button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </Card>

            {/* Honest Unavailable State for Appointments */}
            <Card className="h-fit">
              <div className="flex items-center gap-2 mb-3">
                <CalendarX2 className="h-5 w-5 text-[#65558F]" />
                <h3 className="text-base font-semibold text-[#222629]">Upcoming Appointments</h3>
              </div>
              <div className="rounded-xl bg-[#FAF9F6] border border-dashed border-[#D7CCE9] p-4 space-y-2">
                <Badge tone="neutral">Not Configured</Badge>
                <p className="text-xs text-[#5A626A] leading-relaxed">
                  {data.overview.appointments_notice}
                </p>
              </div>
            </Card>
          </div>
        </div>
      )}
    </AppShell>
  );
}
