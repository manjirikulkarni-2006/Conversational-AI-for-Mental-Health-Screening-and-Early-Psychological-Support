import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  CalendarDays,
  Check,
  Clock,
  Download,
  FileCheck2,
  FileText,
  Lock,
  MessageSquare,
  ShieldCheck,
  UserPlus,
  Users,
  X,
} from 'lucide-react';
import { AppShell } from '../components/layout/AppShell';
import { Badge, Button, Card, EmptyState, LoadingSpinner } from '../components/common/UI';
import { therapistService } from '../services/therapistService';
import { reportService } from '../services/reportService';
import { getErrorMessage } from '../services/api';
import { useToast } from '../context/ToastContext';
import { formatDate, formatDateTime } from '../utils/dateTime';

export default function TherapistDashboard() {
  const [data, setData] = useState(null);
  const [patientReports, setPatientReports] = useState([]);
  const [downloadingConnId, setDownloadingConnId] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [respondingId, setRespondingId] = useState(null);
  const [notes, setNotes] = useState({});

  const { showToast } = useToast();

  const loadDashboard = async () => {
    setLoading(true);
    setError('');
    try {
      const [res, reportsList] = await Promise.all([
        therapistService.getDashboard(),
        reportService.listTherapistPatientReports().catch(() => []),
      ]);
      setData(res);
      setPatientReports(reportsList || []);
    } catch (err) {
      setError(getErrorMessage(err, 'Failed to load therapist dashboard.'));
    } finally {
      setLoading(false);
    }
  };

  const handleDownloadPdf = async (connectionId) => {
    setDownloadingConnId(connectionId);
    try {
      await reportService.downloadTherapistPatientReportPdf(connectionId);
      showToast('Patient mental health report PDF downloaded.', 'success');
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not download patient PDF report.'), 'error');
    } finally {
      setDownloadingConnId(null);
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
                          : 'Verification '}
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

            {/* Appointment Slot Management Shortcut */}
            <Card className="h-fit space-y-3">
              <div className="flex items-center gap-2">
                <CalendarDays className="h-5 w-5 text-[#65558F]" />
                <h3 className="text-base font-semibold text-[#222629]">Appointment Slots</h3>
              </div>
              <p className="text-xs text-[#5A626A] leading-relaxed">
                Publish available consultation dates and time slots, block unavailable times, and
                review upcoming patient bookings.
              </p>
              <Link to="/therapist/appointments" className="block">
                <Button size="sm" variant="secondary" className="w-full">
                  <CalendarDays className="h-4 w-4" />
                  <span>Manage Appointment Slots</span>
                </Button>
              </Link>
            </Card>
          </div>

          {/* Connected Patients & Automated Mental Health Reports */}
          <Card className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="text-base font-semibold text-[#222629]">
                  Connected Patients &amp; Automated Mental Health Reports
                </h3>
                <p className="text-xs text-[#5A626A]">
                  Non-diagnostic screening summaries and downloadable PDF reports (visible only with
                  explicit patient consent).
                </p>
              </div>
              <Link to="/therapist/patients">
                <Button size="sm" variant="outline">
                  <span>Open My Patients</span>
                  <ArrowRight className="h-3.5 w-3.5" />
                </Button>
              </Link>
            </div>

            {patientReports.length === 0 ? (
              <EmptyState
                icon={FileText}
                title="No connected patients yet"
                description="When you accept a patient connection request, their latest automated mental health report status will appear here."
              />
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {patientReports.map((p) => (
                  <div
                    key={p.connection_id}
                    className="p-4 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8] space-y-3"
                  >
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div>
                        <p className="text-sm font-semibold text-[#222629]">{p.patient_name}</p>
                        <p className="text-[11px] text-[#5A626A]">
                          Connected {formatDate(p.connected_at)}
                        </p>
                      </div>
                      {p.share_full_report ? (
                        <Badge tone="sage">
                          <FileCheck2 className="h-3 w-3" />
                          <span>Report Authorized</span>
                        </Badge>
                      ) : (
                        <Badge tone="neutral">
                          <Lock className="h-3 w-3" />
                          <span>Consent Required</span>
                        </Badge>
                      )}
                    </div>

                    {p.share_full_report ? (
                      <div className="grid grid-cols-3 gap-2 text-xs">
                        <div className="p-2 rounded-lg bg-white border border-[#E5E1D8]">
                          <p className="text-[10px] text-[#5A626A]">PHQ-9</p>
                          <p className="font-semibold text-[#222629]">
                            {p.latest_phq9_score !== null && p.latest_phq9_score !== undefined
                              ? `${p.latest_phq9_score}/27`
                              : 'None'}
                          </p>
                        </div>
                        <div className="p-2 rounded-lg bg-white border border-[#E5E1D8]">
                          <p className="text-[10px] text-[#5A626A]">GAD-7</p>
                          <p className="font-semibold text-[#222629]">
                            {p.latest_gad7_score !== null && p.latest_gad7_score !== undefined
                              ? `${p.latest_gad7_score}/21`
                              : 'None'}
                          </p>
                        </div>
                        <div className="p-2 rounded-lg bg-white border border-[#E5E1D8]">
                          <p className="text-[10px] text-[#5A626A]">Mood Avg (30d)</p>
                          <p className="font-semibold text-[#222629]">
                            {p.recent_mood_average !== null && p.recent_mood_average !== undefined
                              ? `${p.recent_mood_average}/10`
                              : 'None'}
                          </p>
                        </div>
                      </div>
                    ) : (
                      <p className="text-xs text-[#5A626A] bg-white p-2.5 rounded-lg border border-[#E5E1D8]">
                        Patient has not yet authorized sharing their full mental health report.
                      </p>
                    )}

                    <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                      <Link to={`/therapist/patients?connection=${p.connection_id}`}>
                        <Button size="sm" variant="secondary">
                          <FileText className="h-3.5 w-3.5" />
                          <span>View Patient Profile &amp; Report</span>
                        </Button>
                      </Link>
                      {p.share_full_report && (
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={downloadingConnId === p.connection_id}
                          onClick={() => handleDownloadPdf(p.connection_id)}
                        >
                          <Download className="h-3.5 w-3.5" />
                          <span>
                            {downloadingConnId === p.connection_id ? 'Downloading...' : 'PDF'}
                          </span>
                        </Button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>
      )}
    </AppShell>
  );
}
