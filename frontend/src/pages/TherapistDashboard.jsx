import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  CalendarClock,
  Check,
  Download,
  Eye,
  FileText,
  MessageSquare,
  Save,
  Send,
  ShieldCheck,
  UserCheck,
  UserPlus,
  Users,
  X,
} from 'lucide-react';
import { AppShell } from '../components/layout/AppShell';
import { Badge, Button, Card, EmptyState, LoadingSpinner } from '../components/common/UI';
import { therapistService } from '../services/therapistService';
import { reportService } from '../services/reportService';
import { useAuth } from '../context/AuthContext';
import { getErrorMessage } from '../services/api';
import { useToast } from '../context/ToastContext';

export default function TherapistDashboard({ section = 'overview' }) {
  const [loading, setLoading] = useState(true);
  const [overview, setOverview] = useState(null);
  const [requests, setRequests] = useState([]);
  const [patients, setPatients] = useState([]);
  const [selectedPatientDetail, setSelectedPatientDetail] = useState(null);
  const [sharedReports, setSharedReports] = useState([]);
  const [appointments, setAppointments] = useState([]);

  // Messaging
  const [activePatientConn, setActivePatientConn] = useState(null);
  const [messages, setMessages] = useState([]);
  const [msgInput, setMsgInput] = useState('');
  const [sendingMsg, setSendingMsg] = useState(false);

  // Professional Profile
  const [profile, setProfile] = useState(null);
  const [profileForm, setProfileForm] = useState({
    qualifications: '',
    specializations_text: '',
    bio: '',
    years_experience: 0,
    languages_text: 'English',
    availability_status: 'available',
    availability_hours: '',
    contact_country_code: '+91',
    contact_phone: '',
    contact_visibility: 'hidden',
    is_accepting_patients: true,
    license_number: '',
    issuing_authority: '',
    verification_notes: '',
  });
  const [savingProfile, setSavingProfile] = useState(false);

  const { user } = useAuth();
  const { showToast } = useToast();

  const loadSection = async () => {
    setLoading(true);
    try {
      if (section === 'overview') {
        const [ov, reqs] = await Promise.all([
          therapistService.dashboardOverview(),
          therapistService.getRequests(),
        ]);
        setOverview(ov);
        setRequests(reqs || []);
      } else if (section === 'patients') {
        const [pts, reqs] = await Promise.all([
          therapistService.getPatients(),
          therapistService.getRequests(),
        ]);
        setPatients(pts || []);
        setRequests(reqs || []);
      } else if (section === 'messages') {
        const pts = await therapistService.getPatients();
        setPatients(pts || []);
      } else if (section === 'reports') {
        const reps = await therapistService.getSharedReports();
        setSharedReports(reps || []);
      } else if (section === 'appointments') {
        const appts = await therapistService.getTherapistAppointments();
        setAppointments(appts || []);
      } else if (section === 'profile') {
        const prof = await therapistService.getOwnProfile();
        setProfile(prof);
        setProfileForm({
          qualifications: prof.qualifications || '',
          specializations_text: (prof.specializations || []).join(', '),
          bio: prof.bio || '',
          years_experience: prof.years_experience || 0,
          languages_text: (prof.languages || ['English']).join(', '),
          availability_status: prof.availability_status || 'available',
          availability_hours: prof.availability_hours || '',
          contact_country_code: prof.contact_country_code || '+91',
          contact_phone: prof.contact_phone || '',
          contact_visibility: prof.contact_visibility || 'hidden',
          is_accepting_patients: Boolean(prof.is_accepting_patients),
          license_number: prof.license_number || '',
          issuing_authority: prof.issuing_authority || '',
          verification_notes: prof.verification_notes || '',
        });
      }
    } catch (err) {
      showToast(getErrorMessage(err, 'Failed to load therapist dashboard.'), 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    setSelectedPatientDetail(null);
    setActivePatientConn(null);
    loadSection();
  }, [section]);

  const handleRespondRequest = async (connectionId, action) => {
    try {
      await therapistService.respondToRequest(connectionId, action);
      showToast(
        action === 'accept' ? 'Patient connection accepted.' : 'Connection request declined.',
        'success'
      );
      await loadSection();
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not respond to request.'), 'error');
    }
  };

  const handleInspectPatient = async (patientId) => {
    try {
      const detail = await therapistService.getPatientDetails(patientId);
      setSelectedPatientDetail(detail);
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not load authorized patient details.'), 'error');
    }
  };

  const openPatientConversation = async (pt) => {
    setActivePatientConn(pt);
    try {
      const msgs = await therapistService.getMessages(pt.connection_id);
      setMessages(msgs || []);
      setPatients((prev) =>
        prev.map((p) => (p.connection_id === pt.connection_id ? { ...p, unread_count: 0 } : p))
      );
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not load messages.'), 'error');
    }
  };

  const handleSendMessage = async (e) => {
    e.preventDefault();
    if (!msgInput.trim() || !activePatientConn || sendingMsg) return;
    setSendingMsg(true);
    try {
      const sent = await therapistService.sendMessage(
        activePatientConn.connection_id,
        msgInput.trim()
      );
      setMessages((prev) => [...prev, sent]);
      setMsgInput('');
    } catch (err) {
      showToast(getErrorMessage(err, 'Failed to send message.'), 'error');
    } finally {
      setSendingMsg(false);
    }
  };

  const handleSaveProfile = async (e) => {
    e.preventDefault();
    setSavingProfile(true);
    try {
      const updated = await therapistService.updateOwnProfile({
        qualifications: profileForm.qualifications,
        specializations: profileForm.specializations_text
          .split(',')
          .map((s) => s.trim())
          .filter(Boolean),
        bio: profileForm.bio,
        years_experience: Number(profileForm.years_experience) || 0,
        languages: profileForm.languages_text
          .split(',')
          .map((l) => l.trim())
          .filter(Boolean),
        availability_status: profileForm.availability_status,
        availability_hours: profileForm.availability_hours,
        contact_country_code: profileForm.contact_country_code,
        contact_phone: profileForm.contact_phone,
        contact_visibility: profileForm.contact_visibility,
        is_accepting_patients: profileForm.is_accepting_patients,
        license_number: profileForm.license_number,
        issuing_authority: profileForm.issuing_authority,
      });
      setProfile(updated);
      showToast('Professional profile saved.', 'success');
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not update profile.'), 'error');
    } finally {
      setSavingProfile(false);
    }
  };

  const handleSubmitVerification = async () => {
    if (!profileForm.qualifications.trim() || !profileForm.license_number.trim() || !profileForm.issuing_authority.trim()) {
      showToast('Enter qualifications, license number, and issuing authority first.', 'error');
      return;
    }
    try {
      const updated = await therapistService.submitVerification({
        qualifications: profileForm.qualifications.trim(),
        license_number: profileForm.license_number.trim(),
        issuing_authority: profileForm.issuing_authority.trim(),
        verification_notes: profileForm.verification_notes.trim() || null,
      });
      setProfile(updated);
      showToast('Verification credentials submitted for review.', 'success');
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not submit verification.'), 'error');
    }
  };

  const handleAppointmentDecision = async (apptId, status) => {
    try {
      const updated = await therapistService.updateAppointment(apptId, { status });
      setAppointments((prev) => prev.map((a) => (a.id === apptId ? updated : a)));
      showToast(`Appointment ${status}.`, 'success');
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not update appointment.'), 'error');
    }
  };

  const titles = {
    overview: ['Therapist Dashboard', 'Manage connected patients, requests, messages, and shared reports.'],
    patients: ['My Patients', 'View connected patients and only explicitly authorized information.'],
    messages: ['Patient Messages', 'Secure, direct conversations with your connected patients.'],
    reports: ['Shared Reports', 'View and download therapy PDF reports explicitly shared with you.'],
    appointments: ['Appointments', 'Review and confirm or decline patient appointment requests.'],
    profile: ['Professional Profile', 'Manage credentials, verification, availability, and contact visibility.'],
  };
  const [pageTitle, pageDesc] = titles[section] || titles.overview;

  return (
    <AppShell title={pageTitle} description={pageDesc}>
      {loading ? (
        <LoadingSpinner label="Loading therapist portal..." />
      ) : (
        <div className="space-y-6">
          {/* OVERVIEW */}
          {section === 'overview' && overview && (
            <>
              <Card className="bg-gradient-to-r from-[#F0F5F2] via-white to-[#F5F3FC] border-[#C3D8CB]">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge tone="sage">Therapist Portal</Badge>
                      <Badge
                        tone={
                          overview.therapist.verification_status === 'verified'
                            ? 'sage'
                            : overview.therapist.verification_status === 'pending_review'
                            ? 'amber'
                            : 'neutral'
                        }
                      >
                        Status: {overview.therapist.verification_status.replace('_', ' ')}
                      </Badge>
                    </div>
                    <h2 className="text-xl font-bold text-[#222629] mt-1.5">
                      Welcome, {overview.therapist.full_name}
                    </h2>
                    <p className="text-xs text-[#5A626A] mt-0.5">
                      Availability: {overview.therapist.availability_status} ·{' '}
                      {overview.therapist.availability_hours}
                    </p>
                  </div>
                  <Link to="/therapist-dashboard/profile">
                    <Button variant="outline" size="sm">
                      <UserCheck className="h-4 w-4" />
                      <span>Manage Profile &amp; Contact</span>
                    </Button>
                  </Link>
                </div>
              </Card>

              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                {[
                  {
                    label: 'Connected Patients',
                    val: overview.stats.connected_patients,
                    to: '/therapist-dashboard/patients',
                    icon: Users,
                  },
                  {
                    label: 'Pending Requests',
                    val: overview.stats.pending_requests,
                    to: '/therapist-dashboard/patients',
                    icon: UserPlus,
                  },
                  {
                    label: 'Unread Messages',
                    val: overview.stats.unread_messages,
                    to: '/therapist-dashboard/messages',
                    icon: MessageSquare,
                  },
                  {
                    label: 'Shared Reports',
                    val: overview.stats.shared_reports,
                    to: '/therapist-dashboard/reports',
                    icon: FileText,
                  },
                ].map((stat) => {
                  const Icon = stat.icon;
                  return (
                    <Link key={stat.label} to={stat.to}>
                      <Card className="hover:border-[#65558F]/50 transition-colors" padding="p-4">
                        <div className="flex items-center justify-between">
                          <span className="text-xs font-semibold uppercase tracking-wider text-[#5A626A]">
                            {stat.label}
                          </span>
                          <Icon className="h-4 w-4 text-[#65558F]" />
                        </div>
                        <p className="text-2xl font-bold text-[#222629] mt-2">{stat.val}</p>
                      </Card>
                    </Link>
                  );
                })}
              </div>

              {/* Pending Connection Requests */}
              <Card>
                <h3 className="text-base font-semibold text-[#222629] mb-4">
                  Pending Connection Requests ({requests.length})
                </h3>
                {requests.length === 0 ? (
                  <p className="text-sm text-[#5A626A]">No pending patient connection requests.</p>
                ) : (
                  <div className="space-y-3">
                    {requests.map((req) => (
                      <div
                        key={req.connection_id}
                        className="p-4 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8] flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                      >
                        <div>
                          <p className="text-sm font-semibold text-[#222629]">{req.patient_name}</p>
                          <p className="text-xs text-[#5A626A]">
                            Requested {new Date(req.created_at).toLocaleString()}
                          </p>
                          {req.request_note && (
                            <p className="text-xs text-[#222629] mt-1 italic">
                              &ldquo;{req.request_note}&rdquo;
                            </p>
                          )}
                        </div>
                        <div className="flex items-center gap-2 shrink-0">
                          <Button
                            size="sm"
                            variant="sage"
                            onClick={() => handleRespondRequest(req.connection_id, 'accept')}
                          >
                            <Check className="h-3.5 w-3.5" />
                            <span>Accept</span>
                          </Button>
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => handleRespondRequest(req.connection_id, 'reject')}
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
            </>
          )}

          {/* MY PATIENTS + AUTHORIZED PATIENT DETAILS */}
          {section === 'patients' && (
            <div className="space-y-6">
              {requests.length > 0 && (
                <Card className="border-amber-200 bg-amber-50/40">
                  <h3 className="text-sm font-semibold text-[#222629] mb-3">
                    Pending Requests ({requests.length})
                  </h3>
                  <div className="space-y-2.5">
                    {requests.map((req) => (
                      <div
                        key={req.connection_id}
                        className="p-3 rounded-xl bg-white border border-[#E5E1D8] flex flex-wrap items-center justify-between gap-3"
                      >
                        <div>
                          <p className="text-sm font-semibold text-[#222629]">{req.patient_name}</p>
                          {req.request_note && (
                            <p className="text-xs text-[#5A626A]">{req.request_note}</p>
                          )}
                        </div>
                        <div className="flex gap-2">
                          <Button
                            size="sm"
                            variant="sage"
                            onClick={() => handleRespondRequest(req.connection_id, 'accept')}
                          >
                            Accept
                          </Button>
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => handleRespondRequest(req.connection_id, 'reject')}
                          >
                            Decline
                          </Button>
                        </div>
                      </div>
                    ))}
                  </div>
                </Card>
              )}

              <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
                <div className="lg:col-span-5 space-y-3">
                  <h3 className="text-sm font-semibold text-[#222629]">
                    Connected Patients ({patients.length})
                  </h3>
                  {patients.length === 0 ? (
                    <EmptyState
                      icon={Users}
                      title="No connected patients yet"
                      description="Accepted patient connections will appear here."
                    />
                  ) : (
                    patients.map((pt) => (
                      <Card key={pt.connection_id} padding="p-4">
                        <div className="flex items-start justify-between gap-2">
                          <div>
                            <p className="text-sm font-semibold text-[#222629]">{pt.patient_name}</p>
                            <p className="text-xs text-[#5A626A]">{pt.patient_email}</p>
                            <div className="flex flex-wrap gap-1.5 mt-2">
                              <Badge tone="sage">Connected</Badge>
                              {pt.unread_count > 0 && (
                                <Badge tone="lavender">{pt.unread_count} unread</Badge>
                              )}
                              <Badge tone="neutral">
                                {pt.shared_reports_count} shared report(s)
                              </Badge>
                            </div>
                          </div>
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => handleInspectPatient(pt.patient_id)}
                          >
                            <Eye className="h-3.5 w-3.5" />
                            <span>Details</span>
                          </Button>
                        </div>
                      </Card>
                    ))
                  )}
                </div>

                <div className="lg:col-span-7">
                  {selectedPatientDetail ? (
                    <Card className="space-y-4">
                      <div className="flex items-start justify-between gap-3">
                        <div>
                          <h3 className="text-base font-semibold text-[#222629]">
                            {selectedPatientDetail.patient.full_name}
                          </h3>
                          <p className="text-xs text-[#5A626A]">
                            {selectedPatientDetail.patient.email}
                          </p>
                        </div>
                        <Badge tone="sage">Authorized View</Badge>
                      </div>

                      <div className="p-3 rounded-xl bg-[#F5F3FC]/60 border border-[#D7CCE9] text-xs text-[#4C3E73]">
                        {selectedPatientDetail.privacy_notice}
                      </div>

                      {/* Shared Reports */}
                      <div>
                        <h4 className="text-xs font-semibold uppercase tracking-wider text-[#5A626A] mb-2">
                          Shared Therapy Reports ({selectedPatientDetail.shared_reports.length})
                        </h4>
                        {selectedPatientDetail.shared_reports.length === 0 ? (
                          <p className="text-xs text-[#5A626A]">
                            No reports explicitly shared by this patient yet.
                          </p>
                        ) : (
                          <div className="space-y-2">
                            {selectedPatientDetail.shared_reports.map((sr) => (
                              <div
                                key={sr.share_id}
                                className="p-3 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8] flex items-center justify-between gap-2 text-xs"
                              >
                                <div>
                                  <p className="font-semibold text-[#222629]">{sr.title}</p>
                                  <p className="text-[#5A626A]">
                                    {sr.date_from} to {sr.date_to}
                                  </p>
                                </div>
                                <Button
                                  size="sm"
                                  variant="outline"
                                  onClick={() =>
                                    reportService.downloadPdf(
                                      sr.report_id,
                                      `Shared_Report_${sr.report_id}.pdf`
                                    )
                                  }
                                >
                                  <Download className="h-3.5 w-3.5" />
                                  <span>PDF</span>
                                </Button>
                              </div>
                            ))}
                          </div>
                        )}
                      </div>

                      {/* Approved Screening Summary */}
                      <div>
                        <h4 className="text-xs font-semibold uppercase tracking-wider text-[#5A626A] mb-2">
                          Approved Screening Summaries
                        </h4>
                        {selectedPatientDetail.approved_screenings === null ? (
                          <p className="text-xs text-[#5A626A]">
                            Patient has not enabled direct screening summary sharing.
                          </p>
                        ) : selectedPatientDetail.approved_screenings.length === 0 ? (
                          <p className="text-xs text-[#5A626A]">No completed screenings yet.</p>
                        ) : (
                          <div className="space-y-1.5 text-xs">
                            {selectedPatientDetail.approved_screenings.map((sc) => (
                              <div
                                key={sc.id}
                                className="p-2.5 rounded-lg bg-[#FAF9F6] border border-[#E5E1D8] flex items-center justify-between"
                              >
                                <span>
                                  <strong>{sc.assessment_type}</strong>: {sc.total_score} (
                                  {sc.severity_level})
                                </span>
                                <span className="text-[#5A626A]">
                                  {sc.completed_at?.slice(0, 10)}
                                </span>
                              </div>
                            ))}
                          </div>
                        )}
                      </div>

                      {/* Approved Mood Summary */}
                      <div>
                        <h4 className="text-xs font-semibold uppercase tracking-wider text-[#5A626A] mb-2">
                          Approved Mood Trend Scores (No Journals)
                        </h4>
                        {selectedPatientDetail.approved_mood_summary === null ? (
                          <p className="text-xs text-[#5A626A]">
                            Patient has not enabled mood trend sharing.
                          </p>
                        ) : selectedPatientDetail.approved_mood_summary.length === 0 ? (
                          <p className="text-xs text-[#5A626A]">No mood entries recorded.</p>
                        ) : (
                          <div className="flex flex-wrap gap-1.5">
                            {selectedPatientDetail.approved_mood_summary.map((m) => (
                              <Badge key={m.id} tone="neutral">
                                {m.recorded_at.slice(0, 10)}: {m.mood_label} ({m.mood_score}/10)
                              </Badge>
                            ))}
                          </div>
                        )}
                      </div>
                    </Card>
                  ) : (
                    <EmptyState
                      icon={ShieldCheck}
                      title="Select a patient to view authorized details"
                      description="Only explicitly shared therapy reports and patient-permitted summaries are displayed."
                    />
                  )}
                </div>
              </div>
            </div>
          )}

          {/* MESSAGES */}
          {section === 'messages' && (
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 h-[560px]">
              <Card className="lg:col-span-4 overflow-y-auto space-y-2" padding="p-3">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-[#5A626A] px-2 py-1">
                  Patient Conversations
                </h3>
                {patients.length === 0 ? (
                  <p className="text-xs text-[#5A626A] px-2 py-4">No connected patients yet.</p>
                ) : (
                  patients.map((pt) => (
                    <button
                      key={pt.connection_id}
                      type="button"
                      onClick={() => openPatientConversation(pt)}
                      className={`w-full text-left p-3 rounded-xl border cursor-pointer transition-colors ${
                        activePatientConn?.connection_id === pt.connection_id
                          ? 'bg-[#F5F3FC] border-[#D7CCE9]'
                          : 'bg-[#FAF9F6] border-[#E5E1D8] hover:bg-white'
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-semibold text-[#222629]">
                          {pt.patient_name}
                        </span>
                        {pt.unread_count > 0 && <Badge tone="lavender">{pt.unread_count}</Badge>}
                      </div>
                      <p className="text-[11px] text-[#5A626A] truncate mt-0.5">
                        {pt.last_message?.content || 'No messages yet'}
                      </p>
                    </button>
                  ))
                )}
              </Card>

              <Card className="lg:col-span-8 flex flex-col overflow-hidden" padding="p-0">
                {activePatientConn ? (
                  <>
                    <div className="px-4 py-3 border-b border-[#E5E1D8] bg-[#FAF9F6]">
                      <h3 className="text-sm font-semibold text-[#222629]">
                        {activePatientConn.patient_name}
                      </h3>
                      <p className="text-[11px] text-[#5A626A]">
                        Direct Therapist–Patient Messaging
                      </p>
                    </div>
                    <div className="flex-1 overflow-y-auto p-4 space-y-3">
                      {messages.map((m) => {
                        const mine = m.sender_id === user?.id;
                        return (
                          <div
                            key={m.id}
                            className={`flex flex-col ${mine ? 'items-end' : 'items-start'}`}
                          >
                            <div
                              className={`max-w-[80%] rounded-2xl px-3.5 py-2.5 text-sm ${
                                mine
                                  ? 'bg-[#446554] text-white rounded-tr-sm'
                                  : 'bg-[#FAF9F6] border border-[#E5E1D8] text-[#222629] rounded-tl-sm'
                              }`}
                            >
                              <p className="whitespace-pre-line">{m.content}</p>
                            </div>
                            <span className="text-[10px] text-[#5A626A] mt-0.5">
                              {new Date(m.created_at).toLocaleString()}
                            </span>
                          </div>
                        );
                      })}
                    </div>
                    <form
                      onSubmit={handleSendMessage}
                      className="p-3 border-t border-[#E5E1D8] flex gap-2 bg-white"
                    >
                      <input
                        type="text"
                        value={msgInput}
                        onChange={(e) => setMsgInput(e.target.value)}
                        placeholder="Write a supportive clinical response..."
                        className="flex-1 rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2 text-sm"
                      />
                      <Button type="submit" variant="sage" disabled={sendingMsg || !msgInput.trim()}>
                        <Send className="h-4 w-4" />
                        <span>Send</span>
                      </Button>
                    </form>
                  </>
                ) : (
                  <div className="h-full flex items-center justify-center p-6">
                    <EmptyState
                      icon={MessageSquare}
                      title="Select a patient conversation"
                      description="Choose a connected patient on the left to view persistent messages."
                    />
                  </div>
                )}
              </Card>
            </div>
          )}

          {/* SHARED REPORTS */}
          {section === 'reports' && (
            <Card>
              <h3 className="text-base font-semibold text-[#222629] mb-4">
                Reports Explicitly Shared With You ({sharedReports.length})
              </h3>
              {sharedReports.length === 0 ? (
                <EmptyState
                  icon={FileText}
                  title="No shared reports yet"
                  description="When a connected patient explicitly consents to share a therapy PDF report with you, it will appear here."
                />
              ) : (
                <div className="space-y-3">
                  {sharedReports.map((sr) => (
                    <div
                      key={sr.share_id}
                      className="p-4 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8] flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                    >
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <h4 className="text-sm font-semibold text-[#222629]">{sr.title}</h4>
                          <Badge tone="sage">Consented</Badge>
                        </div>
                        <p className="text-xs text-[#5A626A] mt-0.5">
                          Patient: <strong>{sr.patient_name}</strong> · Period: {sr.date_from} to{' '}
                          {sr.date_to} · Shared {new Date(sr.shared_at).toLocaleString()}
                        </p>
                        {sr.patient_note && (
                          <p className="text-xs text-[#222629] mt-1 italic">
                            Note: &ldquo;{sr.patient_note}&rdquo;
                          </p>
                        )}
                      </div>
                      <Button
                        size="sm"
                        onClick={() =>
                          reportService.downloadPdf(sr.report_id, `Shared_Report_${sr.report_id}.pdf`)
                        }
                      >
                        <Download className="h-3.5 w-3.5" />
                        <span>Download PDF</span>
                      </Button>
                    </div>
                  ))}
                </div>
              )}
            </Card>
          )}

          {/* APPOINTMENTS */}
          {section === 'appointments' && (
            <Card>
              <h3 className="text-base font-semibold text-[#222629] mb-4">
                Patient Appointment Requests ({appointments.length})
              </h3>
              {appointments.length === 0 ? (
                <EmptyState
                  icon={CalendarClock}
                  title="No appointment requests"
                  description="Appointment requests from connected patients will appear here."
                />
              ) : (
                <div className="space-y-3">
                  {appointments.map((a) => (
                    <div
                      key={a.id}
                      className="p-4 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8] flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                    >
                      <div>
                        <div className="flex items-center gap-2">
                          <p className="text-sm font-semibold text-[#222629]">{a.patient_name}</p>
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
                        </div>
                        <p className="text-xs text-[#5A626A] mt-0.5">
                          Requested: <strong>{a.preferred_datetime}</strong> ({a.appointment_type})
                        </p>
                        {a.notes && <p className="text-xs text-[#222629] mt-1">{a.notes}</p>}
                      </div>
                      {a.status === 'requested' && (
                        <div className="flex gap-2">
                          <Button
                            size="sm"
                            variant="sage"
                            onClick={() => handleAppointmentDecision(a.id, 'confirmed')}
                          >
                            Confirm
                          </Button>
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => handleAppointmentDecision(a.id, 'declined')}
                          >
                            Decline
                          </Button>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </Card>
          )}

          {/* PROFESSIONAL PROFILE */}
          {section === 'profile' && profile && (
            <div className="max-w-4xl space-y-6">
              <Card>
                <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
                  <h3 className="text-base font-semibold text-[#222629]">
                    Professional Details &amp; Contact Settings
                  </h3>
                  <Badge
                    tone={
                      profile.verification_status === 'verified'
                        ? 'sage'
                        : profile.verification_status === 'pending_review'
                        ? 'amber'
                        : 'neutral'
                    }
                  >
                    Verification: {profile.verification_status.replace('_', ' ')}
                  </Badge>
                </div>

                <form onSubmit={handleSaveProfile} className="space-y-4">
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div>
                      <label className="block text-xs font-medium text-[#222629] mb-1">
                        Qualifications
                      </label>
                      <input
                        type="text"
                        value={profileForm.qualifications}
                        onChange={(e) =>
                          setProfileForm((p) => ({ ...p, qualifications: e.target.value }))
                        }
                        placeholder="e.g., M.Phil Clinical Psychology, RCI Licensed"
                        className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2 text-sm"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-medium text-[#222629] mb-1">
                        Specializations (comma-separated)
                      </label>
                      <input
                        type="text"
                        value={profileForm.specializations_text}
                        onChange={(e) =>
                          setProfileForm((p) => ({ ...p, specializations_text: e.target.value }))
                        }
                        placeholder="e.g., CBT, Anxiety, Academic Stress, Sleep"
                        className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2 text-sm"
                      />
                    </div>
                  </div>

                  <div>
                    <label className="block text-xs font-medium text-[#222629] mb-1">
                      Professional Bio
                    </label>
                    <textarea
                      rows={3}
                      value={profileForm.bio}
                      onChange={(e) => setProfileForm((p) => ({ ...p, bio: e.target.value }))}
                      placeholder="Describe your therapeutic approach and areas of focus..."
                      className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] p-3 text-sm"
                    />
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                    <div>
                      <label className="block text-xs font-medium text-[#222629] mb-1">
                        Years of Experience
                      </label>
                      <input
                        type="number"
                        min={0}
                        max={70}
                        value={profileForm.years_experience}
                        onChange={(e) =>
                          setProfileForm((p) => ({ ...p, years_experience: e.target.value }))
                        }
                        className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2 text-sm"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-medium text-[#222629] mb-1">
                        Availability Status
                      </label>
                      <select
                        value={profileForm.availability_status}
                        onChange={(e) =>
                          setProfileForm((p) => ({ ...p, availability_status: e.target.value }))
                        }
                        className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3 py-2 text-sm"
                      >
                        <option value="available">Available</option>
                        <option value="busy">Busy</option>
                        <option value="offline">Offline</option>
                      </select>
                    </div>
                    <div>
                      <label className="block text-xs font-medium text-[#222629] mb-1">
                        Availability Hours
                      </label>
                      <input
                        type="text"
                        value={profileForm.availability_hours}
                        onChange={(e) =>
                          setProfileForm((p) => ({ ...p, availability_hours: e.target.value }))
                        }
                        placeholder="Mon-Fri, 10 AM - 6 PM IST"
                        className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2 text-sm"
                      />
                    </div>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 pt-2 border-t border-[#E5E1D8]">
                    <div>
                      <label className="block text-xs font-medium text-[#222629] mb-1">
                        Country Code
                      </label>
                      <input
                        type="text"
                        value={profileForm.contact_country_code}
                        onChange={(e) =>
                          setProfileForm((p) => ({ ...p, contact_country_code: e.target.value }))
                        }
                        className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2 text-sm"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-medium text-[#222629] mb-1">
                        Professional Contact Number
                      </label>
                      <input
                        type="tel"
                        value={profileForm.contact_phone}
                        onChange={(e) =>
                          setProfileForm((p) => ({ ...p, contact_phone: e.target.value }))
                        }
                        placeholder="Optional clinic/work phone"
                        className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2 text-sm"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-medium text-[#222629] mb-1">
                        Contact Visibility Preference
                      </label>
                      <select
                        value={profileForm.contact_visibility}
                        onChange={(e) =>
                          setProfileForm((p) => ({ ...p, contact_visibility: e.target.value }))
                        }
                        className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3 py-2 text-sm"
                      >
                        <option value="hidden">Hidden (Private)</option>
                        <option value="connected_patients">Connected Patients Only</option>
                        <option value="public">Public (All Discovering Users)</option>
                      </select>
                    </div>
                  </div>

                  <label className="flex items-center gap-2 text-xs text-[#222629] cursor-pointer">
                    <input
                      type="checkbox"
                      checked={profileForm.is_accepting_patients}
                      onChange={(e) =>
                        setProfileForm((p) => ({
                          ...p,
                          is_accepting_patients: e.target.checked,
                        }))
                      }
                    />
                    <span>Currently accepting new patient connection requests</span>
                  </label>

                  <Button type="submit" disabled={savingProfile}>
                    <Save className="h-4 w-4" />
                    <span>{savingProfile ? 'Saving...' : 'Save Professional Profile'}</span>
                  </Button>
                </form>
              </Card>

              <Card>
                <h3 className="text-base font-semibold text-[#222629] mb-2">
                  Credential Verification Workflow
                </h3>
                <p className="text-xs text-[#5A626A] mb-4">
                  Submit your active license/registration number and issuing authority for genuine
                  credential review. Unreviewed profiles display honestly as unverified or pending.
                </p>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mb-4">
                  <div>
                    <label className="block text-xs font-medium text-[#222629] mb-1">
                      License / Registration Number
                    </label>
                    <input
                      type="text"
                      value={profileForm.license_number}
                      onChange={(e) =>
                        setProfileForm((p) => ({ ...p, license_number: e.target.value }))
                      }
                      className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2 text-sm"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-[#222629] mb-1">
                      Issuing Council / Authority
                    </label>
                    <input
                      type="text"
                      value={profileForm.issuing_authority}
                      onChange={(e) =>
                        setProfileForm((p) => ({ ...p, issuing_authority: e.target.value }))
                      }
                      placeholder="e.g., Rehabilitation Council of India (RCI)"
                      className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2 text-sm"
                    />
                  </div>
                </div>
                <Button variant="sage" onClick={handleSubmitVerification}>
                  <ShieldCheck className="h-4 w-4" />
                  <span>Submit Credentials for Verification</span>
                </Button>
              </Card>
            </div>
          )}
        </div>
      )}
    </AppShell>
  );
}
