import React, { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  Activity,
  ClipboardCheck,
  FileText,
  Lock,
  MessageSquare,
  ShieldCheck,
  Users,
} from 'lucide-react';
import { AppShell } from '../components/layout/AppShell';
import { Badge, Button, Card, EmptyState, LoadingSpinner } from '../components/common/UI';
import { MentalHealthReportView } from '../components/reports/MentalHealthReportView';
import { therapistService } from '../services/therapistService';
import { reportService } from '../services/reportService';
import { getErrorMessage } from '../services/api';
import { useToast } from '../context/ToastContext';
import { formatDateTime, formatDate } from '../utils/dateTime';
export default function TherapistPatients() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [patients, setPatients] = useState([]);
  const [selectedId, setSelectedId] = useState(() => {
    const cid = searchParams.get('connection');
    return cid ? Number(cid) : null;
  });
  const [details, setDetails] = useState(null);
  const [reportEnvelope, setReportEnvelope] = useState(null);
  const [loadingReport, setLoadingReport] = useState(false);
  const [downloadingPdf, setDownloadingPdf] = useState(false);
  const [loading, setLoading] = useState(true);
  const [loadingDetails, setLoadingDetails] = useState(false);
  const [error, setError] = useState('');

  const { showToast } = useToast();

  const loadPatients = async () => {
    setLoading(true);
    setError('');
    try {
      const list = await therapistService.getPatients();
      setPatients(list || []);
      if (list?.length > 0 && !selectedId) {
        setSelectedId(list[0].connection_id);
      }
    } catch (err) {
      setError(getErrorMessage(err, 'Failed to load connected patients.'));
    } finally {
      setLoading(false);
    }
  };

  const loadDetails = async (connectionId) => {
    if (!connectionId) {
      setDetails(null);
      setReportEnvelope(null);
      return;
    }
    setLoadingDetails(true);
    setLoadingReport(true);
    try {
      const [res, repRes] = await Promise.all([
        therapistService.getPatientDetails(connectionId),
        reportService.getTherapistPatientReport(connectionId).catch(() => null),
      ]);
      setDetails(res);
      setReportEnvelope(repRes);
    } catch {
      setDetails(null);
      setReportEnvelope(null);
    } finally {
      setLoadingDetails(false);
      setLoadingReport(false);
    }
  };

  const handleRefreshReport = async () => {
    if (!selectedId) return;
    setLoadingReport(true);
    try {
      const repRes = await reportService.getTherapistPatientReport(selectedId);
      setReportEnvelope(repRes);
      showToast('Patient mental health report synced.', 'success');
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not refresh patient report.'), 'error');
    } finally {
      setLoadingReport(false);
    }
  };

  const handleDownloadPdf = async () => {
    if (!selectedId) return;
    setDownloadingPdf(true);
    try {
      await reportService.downloadTherapistPatientReportPdf(selectedId);
      showToast('Patient PDF report downloaded.', 'success');
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not download PDF report.'), 'error');
    } finally {
      setDownloadingPdf(false);
    }
  };

  useEffect(() => {
    loadPatients();
  }, []);

  useEffect(() => {
    if (selectedId) {
      loadDetails(selectedId);
    }
  }, [selectedId]);

  const handleSelectPatient = (cid) => {
    setSelectedId(cid);
    setSearchParams({ connection: String(cid) });
  };

  return (
    <AppShell
      title="My Patients"
      description="View connected patients and records they have explicitly authorized you to review."
    >
      {loading ? (
        <LoadingSpinner label="Loading connected patients..." />
      ) : error ? (
        <Card className="border-rose-200 bg-rose-50/70">
          <p className="text-sm text-rose-800 mb-3">{error}</p>
          <Button variant="outline" size="sm" onClick={loadPatients}>
            Retry
          </Button>
        </Card>
      ) : patients.length === 0 ? (
        <EmptyState
          icon={Users}
          title="No connected patients yet"
          description="Accepted patient connections will appear here. Review pending requests on your Therapist Overview."
          action={
            <Link to="/therapist/dashboard">
              <Button size="sm">Go to Overview</Button>
            </Link>
          }
        />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Patient List */}
          <Card className="lg:col-span-4 space-y-2" padding="p-4">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-[#5A626A] mb-2">
              Connected Patients ({patients.length})
            </h2>
            <div className="space-y-2">
              {patients.map((p) => {
                const active = p.connection_id === selectedId;
                return (
                  <button
                    key={p.connection_id}
                    type="button"
                    onClick={() => handleSelectPatient(p.connection_id)}
                    className={`w-full text-left p-3 rounded-xl border transition-colors cursor-pointer ${active
                        ? 'bg-[#F5F3FC] border-[#65558F]'
                        : 'bg-[#FAF9F6] border-[#E5E1D8] hover:bg-white'
                      }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-sm font-semibold text-[#222629] truncate">
                        {p.patient_name}
                      </span>
                      {p.unread_count > 0 && (
                        <Badge tone="lavender">{p.unread_count} unread</Badge>
                      )}
                    </div>
                    <div className="flex flex-wrap items-center gap-1.5 mt-1.5">
                      <Badge tone="sage">Connected</Badge>
                      {p.has_shared_reports ? (
                        <Badge tone="lavender">Reports Shared</Badge>
                      ) : (
                        <Badge tone="neutral">Reports Private</Badge>
                      )}
                    </div>
                    <p className="text-[11px] text-[#5A626A] mt-1.5">
                      {p.last_message_at
                        ? `Last message: ${formatDateTime(p.last_message_at)}`
                        : `Connected ${formatDate(p.connected_at)}`}
                    </p>
                  </button>
                );
              })}
            </div>
          </Card>

          {/* Patient Details */}
          <div className="lg:col-span-8 space-y-5">
            {loadingDetails ? (
              <LoadingSpinner label="Loading authorized patient details..." />
            ) : details ? (
              <>
                <Card>
                  <div className="flex flex-wrap items-start justify-between gap-4">
                    <div>
                      <Badge tone="sage">Accepted Connection</Badge>
                      <h2 className="text-xl font-bold text-[#222629] mt-2">
                        {details.patient.full_name}
                      </h2>
                      <p className="text-xs text-[#5A626A] mt-0.5">
                        Connected since {formatDate(details.patient.connected_at)}
                      </p>
                    </div>
                    <Link to={`/therapist/messages?connection=${details.connection_id}`}>
                      <Button size="sm">
                        <MessageSquare className="h-4 w-4" />
                        <span>Message Patient</span>
                      </Button>
                    </Link>
                  </div>

                  {details.patient.request_note && (
                    <div className="mt-4 p-3 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8] text-xs text-[#222629]">
                      <strong>Initial Connection Note:</strong> {details.patient.request_note}
                    </div>
                  )}

                  <div className="mt-4 flex items-start gap-2 text-xs text-[#5A626A] bg-[#F5F3FC]/60 border border-[#D7CCE9] rounded-xl p-3">
                    <ShieldCheck className="h-4 w-4 text-[#65558F] shrink-0 mt-0.5" />
                    <span>{details.privacy_notice}</span>
                  </div>
                </Card>

                {/* Patient Mental Health Report Section */}
                <div className="space-y-3">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <FileText className="h-5 w-5 text-[#65558F]" />
                      <h3 className="text-base font-semibold text-[#222629]">
                        Patient Mental Health Report
                      </h3>
                    </div>
                    <Badge tone={reportEnvelope?.report_available ? 'sage' : 'neutral'}>
                      {reportEnvelope?.report_available ? 'Authorized' : 'Consent Required'}
                    </Badge>
                  </div>

                  {loadingReport ? (
                    <LoadingSpinner label="Retrieving patient report..." />
                  ) : reportEnvelope?.report_available && reportEnvelope?.report ? (
                    <MentalHealthReportView
                      report={reportEnvelope.report}
                      onDownloadPdf={handleDownloadPdf}
                      downloadingPdf={downloadingPdf}
                      onRefresh={handleRefreshReport}
                      refreshing={loadingReport}
                    />
                  ) : (
                    <Card>
                      <div className="flex items-start gap-2.5 text-xs text-[#5A626A] p-3 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8]">
                        <Lock className="h-4 w-4 text-[#65558F] shrink-0 mt-0.5" />
                        <span>
                          {reportEnvelope?.access_notice ||
                            'This patient has not yet enabled sharing for their automated Mental Health Screening Report.'}
                        </span>
                      </div>
                    </Card>
                  )}
                </div>

                {/* Shared Assessments */}
                <Card>
                  <div className="flex items-center justify-between mb-3">
                    <div className="flex items-center gap-2">
                      <ClipboardCheck className="h-4.5 w-4.5 text-[#65558F]" />
                      <h3 className="text-base font-semibold text-[#222629]">
                        Shared Screening Summaries (PHQ-9 / GAD-7)
                      </h3>
                    </div>
                    <Badge tone={details.consent.share_assessments ? 'sage' : 'neutral'}>
                      {details.consent.share_assessments ? 'Authorized' : 'Not Shared'}
                    </Badge>
                  </div>

                  {!details.consent.share_assessments ? (
                    <div className="flex items-center gap-2 text-xs text-[#5A626A] p-3 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8]">
                      <Lock className="h-4 w-4 shrink-0" />
                      <span>
                        This patient has not enabled sharing for screening summaries.
                      </span>
                    </div>
                  ) : details.shared_assessments?.length === 0 ? (
                    <p className="text-xs text-[#5A626A]">
                      Patient authorized sharing, but has no completed screenings yet.
                    </p>
                  ) : (
                    <div className="space-y-2">
                      {details.shared_assessments.map((a) => (
                        <div
                          key={a.id}
                          className="p-3 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8] flex flex-wrap items-center justify-between gap-2"
                        >
                          <div>
                            <p className="text-sm font-semibold text-[#222629]">
                              {a.assessment_type} · Score {a.total_score}
                            </p>
                            <p className="text-[11px] text-[#5A626A]">
                              Completed{' '}
                              {a.completed_at ? formatDateTime(a.completed_at) : 'Recently'}
                            </p>
                          </div>
                          <div className="flex items-center gap-1.5">
                            <Badge tone="lavender">{a.severity_level}</Badge>
                            {a.item9_flagged && <Badge tone="rose">Item 9 Flagged</Badge>}
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </Card>

                {/* Shared Mood Summary */}
                <Card>
                  <div className="flex items-center justify-between mb-3">
                    <div className="flex items-center gap-2">
                      <Activity className="h-4.5 w-4.5 text-[#446554]" />
                      <h3 className="text-base font-semibold text-[#222629]">
                        Shared Mood Summary
                      </h3>
                    </div>
                    <Badge tone={details.consent.share_mood_summary ? 'sage' : 'neutral'}>
                      {details.consent.share_mood_summary ? 'Authorized' : 'Not Shared'}
                    </Badge>
                  </div>

                  {!details.consent.share_mood_summary ? (
                    <div className="flex items-center gap-2 text-xs text-[#5A626A] p-3 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8]">
                      <Lock className="h-4 w-4 shrink-0" />
                      <span>This patient has not enabled sharing for mood summaries.</span>
                    </div>
                  ) : !details.shared_mood_summary ||
                    details.shared_mood_summary.entries.length === 0 ? (
                    <p className="text-xs text-[#5A626A]">
                      Patient authorized sharing, but has no mood entries recorded yet.
                    </p>
                  ) : (
                    <div className="space-y-3">
                      <p className="text-xs text-[#5A626A]">
                        Recent {details.shared_mood_summary.recent_count} check-ins · Average score:{' '}
                        <strong className="text-[#222629]">
                          {details.shared_mood_summary.average_score}/10
                        </strong>
                      </p>
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                        {details.shared_mood_summary.entries.map((m) => (
                          <div
                            key={m.id}
                            className="p-2.5 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8] flex items-center justify-between text-xs"
                          >
                            <div>
                              <span className="font-semibold text-[#222629]">{m.mood_label}</span>
                              <p className="text-[11px] text-[#5A626A]">
                                {formatDate(m.recorded_at)}
                              </p>
                            </div>
                            <Badge tone="sage">{m.mood_score}/10</Badge>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </Card>
              </>
            ) : null}
          </div>
        </div>
      )}
    </AppShell>
  );
}
