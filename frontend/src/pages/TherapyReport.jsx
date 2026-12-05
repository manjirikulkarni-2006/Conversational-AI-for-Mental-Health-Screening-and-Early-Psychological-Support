import React, { useEffect, useState } from 'react';
import {
  CheckSquare,
  Download,
  FileText,
  Plus,
  RefreshCw,
  Share2,
  ShieldCheck,
  Square,
  Trash2,
  X,
} from 'lucide-react';
import { AppShell } from '../components/layout/AppShell';
import { Badge, Button, Card, EmptyState, LoadingSpinner } from '../components/common/UI';
import { reportService } from '../services/reportService';
import { therapistService } from '../services/therapistService';
import { getErrorMessage } from '../services/api';
import { useToast } from '../context/ToastContext';

const ALL_SECTIONS = [
  { id: 'user_info', label: 'Client Info & Date Range' },
  { id: 'concerns_triggers', label: 'Main Concerns & Triggers' },
  { id: 'mood_history', label: 'Mood History & Trends' },
  { id: 'screenings', label: 'PHQ-9 & GAD-7 Screening History' },
  { id: 'cbt_activities', label: 'Completed CBT & Self-Help Activities' },
  { id: 'journal_entries', label: 'Selected Journal Entries' },
  { id: 'observations_topics', label: 'Observations & Discussion Topics' },
];

function isoDaysAgo(days) {
  const d = new Date();
  d.setDate(d.getDate() - days);
  return d.toISOString().slice(0, 10);
}

export default function TherapyReport() {
  const [dateFrom, setDateFrom] = useState(isoDaysAgo(30));
  const [dateTo, setDateTo] = useState(new Date().toISOString().slice(0, 10));
  const [preview, setPreview] = useState(null);
  const [loadingPreview, setLoadingPreview] = useState(true);
  const [generating, setGenerating] = useState(false);

  // User-editable selections before PDF generation
  const [title, setTitle] = useState('Personalized Mental Well-Being & Therapy Summary');
  const [includedSections, setIncludedSections] = useState(ALL_SECTIONS.map((s) => s.id));
  const [mainConcerns, setMainConcerns] = useState([]);
  const [newConcern, setNewConcern] = useState('');
  const [userTriggers, setUserTriggers] = useState([]);
  const [userStatements, setUserStatements] = useState('');
  const [discussionTopics, setDiscussionTopics] = useState([]);
  const [newTopic, setNewTopic] = useState('');
  const [approvedAiObs, setApprovedAiObs] = useState([]);
  const [selectedMoodIds, setSelectedMoodIds] = useState([]);
  const [selectedAssessmentIds, setSelectedAssessmentIds] = useState([]);
  const [selectedExerciseIds, setSelectedExerciseIds] = useState([]);
  const [selectedJournalKeys, setSelectedJournalKeys] = useState([]);

  // History & Sharing
  const [reports, setReports] = useState([]);
  const [acceptedTherapists, setAcceptedTherapists] = useState([]);
  const [shareModalReport, setShareModalReport] = useState(null);
  const [shareForm, setShareForm] = useState({
    therapist_id: '',
    consent_confirmed: false,
    patient_note: '',
  });
  const [sharing, setSharing] = useState(false);

  const { showToast } = useToast();

  const loadPreview = async (from = dateFrom, to = dateTo) => {
    setLoadingPreview(true);
    try {
      const data = await reportService.preview(from, to);
      setPreview(data);
      setMainConcerns(data.suggested_concerns || []);
      setUserTriggers((data.recorded_triggers || []).map((t) => t.trigger));
      setDiscussionTopics(data.default_discussion_topics || []);
      setApprovedAiObs(data.ai_observations || []);
      setSelectedMoodIds((data.mood_records || []).map((m) => m.id));
      setSelectedAssessmentIds((data.screening_records || []).map((a) => a.id));
      setSelectedExerciseIds((data.activity_records || []).map((e) => e.id));
      setSelectedJournalKeys((data.journal_entries || []).map((j) => j.key));
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not load report preview.'), 'error');
    } finally {
      setLoadingPreview(false);
    }
  };

  const loadHistoryAndTherapists = async () => {
    try {
      const [repList, conns] = await Promise.all([
        reportService.list(),
        therapistService.myConnections(),
      ]);
      setReports(repList || []);
      setAcceptedTherapists(
        (conns || [])
          .filter((c) => c.status === 'accepted')
          .map((c) => c.therapist)
      );
    } catch {
      // Non-blocking
    }
  };

  useEffect(() => {
    loadPreview();
    loadHistoryAndTherapists();
  }, []);

  const toggleItem = (list, setter, val) => {
    setter(list.includes(val) ? list.filter((x) => x !== val) : [...list, val]);
  };

  const handleGenerate = async (e) => {
    e.preventDefault();
    setGenerating(true);
    try {
      const created = await reportService.generate({
        title: title.trim() || 'Personalized Mental Well-Being & Therapy Summary',
        date_from: dateFrom,
        date_to: dateTo,
        included_sections: includedSections,
        main_concerns: mainConcerns,
        user_reported_triggers: userTriggers,
        user_statements: userStatements,
        discussion_topics: discussionTopics,
        approved_ai_observations: approvedAiObs,
        selected_mood_ids: selectedMoodIds,
        selected_assessment_ids: selectedAssessmentIds,
        selected_exercise_ids: selectedExerciseIds,
        selected_journal_keys: selectedJournalKeys,
      });
      setReports((prev) => [created, ...prev]);
      showToast('PDF therapy report generated and saved.', 'success');
      await reportService.downloadPdf(created.id, `MindCare_Therapy_Report_${created.id}.pdf`);
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not generate PDF report.'), 'error');
    } finally {
      setGenerating(false);
    }
  };

  const handleShareSubmit = async (e) => {
    e.preventDefault();
    if (!shareForm.therapist_id) {
      showToast('Please select a connected therapist.', 'error');
      return;
    }
    if (!shareForm.consent_confirmed) {
      showToast('Explicit consent confirmation is required before sharing.', 'error');
      return;
    }
    setSharing(true);
    try {
      await reportService.share(shareModalReport.id, {
        therapist_id: Number(shareForm.therapist_id),
        consent_confirmed: true,
        patient_note: shareForm.patient_note.trim() || null,
      });
      showToast('Report shared securely with your therapist.', 'success');
      setShareModalReport(null);
      setShareForm({ therapist_id: '', consent_confirmed: false, patient_note: '' });
      await loadHistoryAndTherapists();
    } catch (err) {
      showToast(getErrorMessage(err, 'Failed to share report.'), 'error');
    } finally {
      setSharing(false);
    }
  };

  const handleRevokeShare = async (reportId, shareId) => {
    try {
      await reportService.revokeShare(reportId, shareId);
      showToast('Report sharing access revoked.', 'info');
      await loadHistoryAndTherapists();
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not revoke sharing access.'), 'error');
    }
  };

  const handleDeleteReport = async (reportId) => {
    try {
      await reportService.remove(reportId);
      setReports((prev) => prev.filter((r) => r.id !== reportId));
      showToast('Report deleted.', 'success');
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not delete report.'), 'error');
    }
  };

  return (
    <AppShell
      title="Prepare My Therapy Report"
      description="Review, customize, and export a non-diagnostic PDF summary from your real wellness records."
    >
      <div className="space-y-6">
        {/* Privacy & Non-Diagnostic Notice */}
        <Card className="bg-[#F5F3FC]/50 border-[#D7CCE9]" padding="p-4">
          <div className="flex items-start gap-3">
            <ShieldCheck className="h-5 w-5 text-[#65558F] shrink-0 mt-0.5" />
            <div className="text-xs text-[#4C535A] leading-relaxed">
              <strong className="text-[#222629]">Your Privacy &amp; Control:</strong> Screening
              results (PHQ-9 &amp; GAD-7) are presented strictly as self-report indicators—never as
              medical diagnoses. Emergency contacts and full AI chat logs are never included. You
              choose every section and entry before creating or sharing a PDF.
            </div>
          </div>
        </Card>

        {/* Date Range Picker */}
        <Card padding="p-4">
          <div className="flex flex-col sm:flex-row sm:items-end gap-3 justify-between">
            <div className="flex flex-wrap items-end gap-3">
              <div>
                <label className="block text-xs font-medium text-[#222629] mb-1">From Date</label>
                <input
                  type="date"
                  value={dateFrom}
                  onChange={(e) => setDateFrom(e.target.value)}
                  className="rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-[#222629] mb-1">To Date</label>
                <input
                  type="date"
                  value={dateTo}
                  onChange={(e) => setDateTo(e.target.value)}
                  className="rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3 py-2 text-sm"
                />
              </div>
              <Button variant="secondary" onClick={() => loadPreview(dateFrom, dateTo)}>
                <RefreshCw className="h-4 w-4" />
                <span>Refresh Records Preview</span>
              </Button>
            </div>
          </div>
        </Card>

        {loadingPreview ? (
          <LoadingSpinner label="Gathering your records for preview..." />
        ) : (
          preview && (
            <form onSubmit={handleGenerate} className="space-y-6">
              {/* Report Title & Sections Toggle */}
              <Card>
                <h2 className="text-base font-semibold text-[#222629] mb-3">
                  1. Customize Report Title &amp; Sections
                </h2>
                <div className="mb-4">
                  <label className="block text-xs font-medium text-[#222629] mb-1">
                    Report Title
                  </label>
                  <input
                    type="text"
                    required
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                    className="w-full max-w-xl rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2 text-sm"
                  />
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5">
                  {ALL_SECTIONS.map((sec) => {
                    const checked = includedSections.includes(sec.id);
                    return (
                      <button
                        key={sec.id}
                        type="button"
                        onClick={() => toggleItem(includedSections, setIncludedSections, sec.id)}
                        className={`flex items-center gap-2 p-2.5 rounded-xl border text-left text-xs font-medium cursor-pointer transition-colors ${
                          checked
                            ? 'bg-[#F5F3FC] border-[#65558F] text-[#4C3E73]'
                            : 'bg-[#FAF9F6] border-[#E5E1D8] text-[#5A626A]'
                        }`}
                      >
                        {checked ? (
                          <CheckSquare className="h-4 w-4 shrink-0 text-[#65558F]" />
                        ) : (
                          <Square className="h-4 w-4 shrink-0" />
                        )}
                        <span>{sec.label}</span>
                      </button>
                    );
                  })}
                </div>
              </Card>

              {/* User Statements, Main Concerns & Discussion Topics */}
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                <Card>
                  <div className="flex items-center justify-between mb-3">
                    <h2 className="text-base font-semibold text-[#222629]">
                      2. Your Concerns &amp; Personal Statement
                    </h2>
                    <Badge tone="lavender">User Statement</Badge>
                  </div>

                  <div className="space-y-3">
                    <div>
                      <label className="block text-xs font-medium text-[#222629] mb-1">
                        Main Concerns (click × to remove)
                      </label>
                      <div className="flex flex-wrap gap-1.5 mb-2">
                        {mainConcerns.map((c) => (
                          <span
                            key={c}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-[#F5F3FC] border border-[#D7CCE9] text-xs text-[#4C3E73]"
                          >
                            {c}
                            <button
                              type="button"
                              onClick={() => setMainConcerns((p) => p.filter((x) => x !== c))}
                              className="cursor-pointer"
                            >
                              <X className="h-3 w-3" />
                            </button>
                          </span>
                        ))}
                      </div>
                      <div className="flex gap-2">
                        <input
                          type="text"
                          value={newConcern}
                          onChange={(e) => setNewConcern(e.target.value)}
                          placeholder="Add concern (e.g., exam anxiety, sleep schedule)"
                          className="flex-1 rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3 py-1.5 text-xs"
                        />
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => {
                            if (newConcern.trim()) {
                              setMainConcerns((p) => [...p, newConcern.trim()]);
                              setNewConcern('');
                            }
                          }}
                        >
                          <Plus className="h-3.5 w-3.5" />
                          <span>Add</span>
                        </Button>
                      </div>
                    </div>

                    <div>
                      <label className="block text-xs font-medium text-[#222629] mb-1">
                        Personal Summary / Notes for Therapist (Optional)
                      </label>
                      <textarea
                        rows={4}
                        value={userStatements}
                        onChange={(e) => setUserStatements(e.target.value)}
                        placeholder="Write in your own words how you have been feeling or what you want your therapist to know..."
                        className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] p-3 text-xs sm:text-sm"
                      />
                    </div>
                  </div>
                </Card>

                <Card>
                  <div className="flex items-center justify-between mb-3">
                    <h2 className="text-base font-semibold text-[#222629]">
                      3. Discussion Topics &amp; AI Summaries
                    </h2>
                    <Badge tone="sage">Editable &amp; Approvable</Badge>
                  </div>

                  <div className="space-y-4">
                    <div>
                      <label className="block text-xs font-medium text-[#222629] mb-1.5">
                        Therapist Discussion Topics (User-Selected)
                      </label>
                      <div className="space-y-1.5 mb-2">
                        {discussionTopics.map((topic, idx) => (
                          <div
                            key={`${topic}-${idx}`}
                            className="flex items-center justify-between gap-2 px-3 py-1.5 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8] text-xs"
                          >
                            <span>{topic}</span>
                            <button
                              type="button"
                              onClick={() =>
                                setDiscussionTopics((p) => p.filter((_, i) => i !== idx))
                              }
                              className="text-[#5A626A] hover:text-rose-600 cursor-pointer"
                            >
                              <X className="h-3.5 w-3.5" />
                            </button>
                          </div>
                        ))}
                      </div>
                      <div className="flex gap-2">
                        <input
                          type="text"
                          value={newTopic}
                          onChange={(e) => setNewTopic(e.target.value)}
                          placeholder="Add topic to discuss in therapy"
                          className="flex-1 rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3 py-1.5 text-xs"
                        />
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => {
                            if (newTopic.trim()) {
                              setDiscussionTopics((p) => [...p, newTopic.trim()]);
                              setNewTopic('');
                            }
                          }}
                        >
                          <Plus className="h-3.5 w-3.5" />
                          <span>Add</span>
                        </Button>
                      </div>
                    </div>

                    <div>
                      <label className="block text-xs font-medium text-[#222629] mb-1.5">
                        System / AI-Generated Summaries (Uncheck to exclude)
                      </label>
                      <div className="space-y-1.5">
                        {(preview.ai_observations || []).map((obs, idx) => {
                          const approved = approvedAiObs.includes(obs);
                          return (
                            <label
                              key={idx}
                              className="flex items-start gap-2 p-2 rounded-xl bg-[#F0F5F2]/60 border border-[#C3D8CB] text-xs cursor-pointer"
                            >
                              <input
                                type="checkbox"
                                checked={approved}
                                onChange={() => toggleItem(approvedAiObs, setApprovedAiObs, obs)}
                                className="mt-0.5"
                              />
                              <span className="text-[#222629]">{obs}</span>
                            </label>
                          );
                        })}
                      </div>
                    </div>
                  </div>
                </Card>
              </div>

              {/* Select / Exclude Individual Database Records */}
              <Card>
                <h2 className="text-base font-semibold text-[#222629] mb-4">
                  4. Review &amp; Select Recorded Data &amp; Journal Entries
                </h2>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-5 text-xs">
                  {/* Moods */}
                  <div className="space-y-2">
                    <p className="font-semibold text-[#222629]">
                      Mood Logs ({selectedMoodIds.length}/{preview.mood_records.length} selected)
                    </p>
                    {preview.mood_records.length === 0 ? (
                      <p className="text-[#5A626A]">No mood logs in this date range.</p>
                    ) : (
                      <div className="max-h-44 overflow-y-auto space-y-1.5 pr-1">
                        {preview.mood_records.map((m) => (
                          <label
                            key={m.id}
                            className="flex items-center gap-2 p-2 rounded-lg bg-[#FAF9F6] border border-[#E5E1D8] cursor-pointer"
                          >
                            <input
                              type="checkbox"
                              checked={selectedMoodIds.includes(m.id)}
                              onChange={() => toggleItem(selectedMoodIds, setSelectedMoodIds, m.id)}
                            />
                            <span>
                              {m.date} · <strong>{m.mood_label}</strong> ({m.mood_score}/10)
                            </span>
                          </label>
                        ))}
                      </div>
                    )}
                  </div>

                  {/* Screenings */}
                  <div className="space-y-2">
                    <p className="font-semibold text-[#222629]">
                      Screenings ({selectedAssessmentIds.length}/{preview.screening_records.length}{' '}
                      selected)
                    </p>
                    {preview.screening_records.length === 0 ? (
                      <p className="text-[#5A626A]">No completed screenings in this date range.</p>
                    ) : (
                      <div className="max-h-44 overflow-y-auto space-y-1.5 pr-1">
                        {preview.screening_records.map((a) => (
                          <label
                            key={a.id}
                            className="flex items-center gap-2 p-2 rounded-lg bg-[#FAF9F6] border border-[#E5E1D8] cursor-pointer"
                          >
                            <input
                              type="checkbox"
                              checked={selectedAssessmentIds.includes(a.id)}
                              onChange={() =>
                                toggleItem(selectedAssessmentIds, setSelectedAssessmentIds, a.id)
                              }
                            />
                            <span>
                              {a.date} · <strong>{a.assessment_type}</strong>: {a.total_score} (
                              {a.severity_level})
                            </span>
                          </label>
                        ))}
                      </div>
                    )}
                  </div>

                  {/* CBT Activities */}
                  <div className="space-y-2">
                    <p className="font-semibold text-[#222629]">
                      CBT Activities ({selectedExerciseIds.length}/{preview.activity_records.length}{' '}
                      selected)
                    </p>
                    {preview.activity_records.length === 0 ? (
                      <p className="text-[#5A626A]">No CBT sessions in this date range.</p>
                    ) : (
                      <div className="max-h-44 overflow-y-auto space-y-1.5 pr-1">
                        {preview.activity_records.map((ex) => (
                          <label
                            key={ex.id}
                            className="flex items-center gap-2 p-2 rounded-lg bg-[#FAF9F6] border border-[#E5E1D8] cursor-pointer"
                          >
                            <input
                              type="checkbox"
                              checked={selectedExerciseIds.includes(ex.id)}
                              onChange={() =>
                                toggleItem(selectedExerciseIds, setSelectedExerciseIds, ex.id)
                              }
                            />
                            <span>
                              {ex.date} · <strong>{ex.title}</strong> ({ex.status})
                            </span>
                          </label>
                        ))}
                      </div>
                    )}
                  </div>

                  {/* Journal Entries */}
                  <div className="space-y-2">
                    <p className="font-semibold text-[#222629]">
                      Journal Entries ({selectedJournalKeys.length}/{preview.journal_entries.length}{' '}
                      selected)
                    </p>
                    {preview.journal_entries.length === 0 ? (
                      <p className="text-[#5A626A]">No journal entries in this date range.</p>
                    ) : (
                      <div className="max-h-44 overflow-y-auto space-y-1.5 pr-1">
                        {preview.journal_entries.map((j) => (
                          <label
                            key={j.key}
                            className="flex items-start gap-2 p-2 rounded-lg bg-[#FAF9F6] border border-[#E5E1D8] cursor-pointer"
                          >
                            <input
                              type="checkbox"
                              className="mt-0.5"
                              checked={selectedJournalKeys.includes(j.key)}
                              onChange={() =>
                                toggleItem(selectedJournalKeys, setSelectedJournalKeys, j.key)
                              }
                            />
                            <span className="line-clamp-2">
                              {j.date} · <strong>{j.label}:</strong> {j.text}
                            </span>
                          </label>
                        ))}
                      </div>
                    )}
                  </div>
                </div>

                <div className="mt-6 pt-4 border-t border-[#E5E1D8] flex justify-end">
                  <Button type="submit" size="lg" disabled={generating}>
                    <FileText className="h-4 w-4" />
                    <span>{generating ? 'Generating PDF...' : 'Generate & Download PDF Report'}</span>
                  </Button>
                </div>
              </Card>
            </form>
          )
        )}

        {/* Saved Reports & Sharing History */}
        <Card>
          <h2 className="text-base font-semibold text-[#222629] mb-4">
            Generated Reports &amp; Sharing History ({reports.length})
          </h2>
          {reports.length === 0 ? (
            <EmptyState
              icon={FileText}
              title="No therapy reports generated yet"
              description="Customize your records above and click Generate & Download PDF Report to create your first report."
            />
          ) : (
            <div className="space-y-3">
              {reports.map((rep) => (
                <div
                  key={rep.id}
                  className="p-4 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8] space-y-3"
                >
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                    <div>
                      <h3 className="text-sm font-semibold text-[#222629]">{rep.title}</h3>
                      <p className="text-xs text-[#5A626A] mt-0.5">
                        Period: {rep.date_from} to {rep.date_to} · Created{' '}
                        {new Date(rep.created_at).toLocaleString()}
                      </p>
                    </div>
                    <div className="flex flex-wrap items-center gap-2 shrink-0">
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() =>
                          reportService.downloadPdf(rep.id, `MindCare_Therapy_Report_${rep.id}.pdf`)
                        }
                      >
                        <Download className="h-3.5 w-3.5" />
                        <span>Download PDF</span>
                      </Button>
                      <Button
                        size="sm"
                        variant="sage"
                        onClick={() => {
                          setShareModalReport(rep);
                          setShareForm({
                            therapist_id: acceptedTherapists[0]?.user_id
                              ? String(acceptedTherapists[0].user_id)
                              : '',
                            consent_confirmed: false,
                            patient_note: '',
                          });
                        }}
                      >
                        <Share2 className="h-3.5 w-3.5" />
                        <span>Share with Therapist</span>
                      </Button>
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => handleDeleteReport(rep.id)}
                        className="text-rose-700 hover:bg-rose-50"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </Button>
                    </div>
                  </div>

                  {rep.shares && rep.shares.length > 0 && (
                    <div className="pt-2 border-t border-[#E5E1D8] space-y-1.5">
                      <p className="text-[11px] font-semibold uppercase tracking-wider text-[#5A626A]">
                        Sharing History
                      </p>
                      {rep.shares.map((sh) => (
                        <div
                          key={sh.id}
                          className="flex flex-wrap items-center justify-between gap-2 text-xs bg-white px-3 py-2 rounded-lg border border-[#E5E1D8]"
                        >
                          <div>
                            <span className="font-semibold text-[#222629]">
                              {sh.therapist_name}
                            </span>{' '}
                            · Shared {new Date(sh.shared_at).toLocaleString()}
                            {sh.revoked_at ? (
                              <Badge tone="neutral" className="ml-2">
                                Access Revoked
                              </Badge>
                            ) : (
                              <Badge tone="sage" className="ml-2">
                                Active Consent
                              </Badge>
                            )}
                          </div>
                          {!sh.revoked_at && (
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() => handleRevokeShare(rep.id, sh.id)}
                            >
                              Revoke Access
                            </Button>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>

      {/* Explicit Consent Share Modal */}
      {shareModalReport && (
        <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-[1px] flex items-center justify-center p-4">
          <Card className="max-w-lg w-full">
            <div className="flex items-center justify-between mb-3">
              <h3 className="text-base font-semibold text-[#222629]">
                Share Therapy Report with Consent
              </h3>
              <button
                type="button"
                onClick={() => setShareModalReport(null)}
                className="p-1 text-[#5A626A] hover:text-[#222629] cursor-pointer"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            {acceptedTherapists.length === 0 ? (
              <div className="space-y-3 text-sm text-[#5A626A]">
                <p>
                  You do not have an accepted therapist connection yet. Visit{' '}
                  <strong>My Therapist</strong> to connect with a therapist first.
                </p>
                <Button variant="outline" onClick={() => setShareModalReport(null)}>
                  Close
                </Button>
              </div>
            ) : (
              <form onSubmit={handleShareSubmit} className="space-y-4">
                <div>
                  <label className="block text-xs font-medium text-[#222629] mb-1">
                    Select Connected Therapist *
                  </label>
                  <select
                    required
                    value={shareForm.therapist_id}
                    onChange={(e) =>
                      setShareForm((p) => ({ ...p, therapist_id: e.target.value }))
                    }
                    className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3 py-2 text-sm"
                  >
                    <option value="">Choose a therapist...</option>
                    {acceptedTherapists.map((t) => (
                      <option key={t.user_id} value={t.user_id}>
                        {t.full_name} {t.qualifications ? `(${t.qualifications})` : ''}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-medium text-[#222629] mb-1">
                    Note for Therapist (Optional)
                  </label>
                  <textarea
                    rows={2}
                    value={shareForm.patient_note}
                    onChange={(e) =>
                      setShareForm((p) => ({ ...p, patient_note: e.target.value }))
                    }
                    placeholder="Optional context before your next session..."
                    className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] p-2.5 text-sm"
                  />
                </div>

                <label className="flex items-start gap-2.5 p-3 rounded-xl bg-[#F5F3FC] border border-[#D7CCE9] text-xs text-[#222629] cursor-pointer">
                  <input
                    type="checkbox"
                    checked={shareForm.consent_confirmed}
                    onChange={(e) =>
                      setShareForm((p) => ({ ...p, consent_confirmed: e.target.checked }))
                    }
                    className="mt-0.5"
                  />
                  <span>
                    <strong>Explicit Sharing Consent:</strong> I consent to sharing &ldquo;
                    {shareModalReport.title}&rdquo; with this therapist. I can revoke access anytime.
                  </span>
                </label>

                <div className="flex justify-end gap-2">
                  <Button
                    type="button"
                    variant="outline"
                    onClick={() => setShareModalReport(null)}
                  >
                    Cancel
                  </Button>
                  <Button type="submit" variant="sage" disabled={sharing}>
                    <Share2 className="h-4 w-4" />
                    <span>{sharing ? 'Sharing...' : 'Confirm & Share Report'}</span>
                  </Button>
                </div>
              </form>
            )}
          </Card>
        </div>
      )}
    </AppShell>
  );
}
