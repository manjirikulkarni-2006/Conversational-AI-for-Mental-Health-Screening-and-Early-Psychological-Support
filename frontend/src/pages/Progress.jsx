import React, { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  Activity,
  Calendar,
  CheckCircle2,
  Download,
  FileText,
  History,
  Plus,
  ShieldCheck,
  Smile,
  Sparkles,
  X,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { AppShell } from '../components/layout/AppShell';
import { Badge, Button, Card, EmptyState, LoadingSpinner } from '../components/common/UI';
import { MentalHealthReportView } from '../components/reports/MentalHealthReportView';
import { moodService } from '../services/moodService';
import { progressService } from '../services/progressService';
import { exerciseService } from '../services/exerciseService';
import { reportService } from '../services/reportService';
import { getErrorMessage } from '../services/api';
import { useToast } from '../context/ToastContext';
import { formatDate, formatDateTime } from '../utils/dateTime';
const MOOD_OPTIONS = [
  'Calm',
  'Content',
  'Hopeful',
  'Neutral',
  'Tired',
  'Stressed',
  'Anxious',
  'Sad',
  'Overwhelmed',
];

const COMMON_TRIGGERS = [
  'Sleep',
  'Work / Study',
  'Deadlines',
  'Social / Family',
  'Health',
  'Finances',
  'Loneliness',
];

export default function Progress() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [days, setDays] = useState(30);
  const [overview, setOverview] = useState(null);
  const [weekly, setWeekly] = useState(null);
  const [moodHistory, setMoodHistory] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showMoodModal, setShowMoodModal] = useState(searchParams.get('logMood') === '1');
  const [myReport, setMyReport] = useState(null);
  const [reportHistory, setReportHistory] = useState([]);
  const [reportAccessLogs, setReportAccessLogs] = useState([]);
  const [showFullReport, setShowFullReport] = useState(false);
  const [loadingReport, setLoadingReport] = useState(false);
  const [downloadingPdf, setDownloadingPdf] = useState(false);

  const [moodForm, setMoodForm] = useState({
    mood_label: 'Calm',
    mood_score: 6,
    energy_level: 6,
    journal_text: '',
    triggers: [],
    custom_trigger: '',
  });
  const [savingMood, setSavingMood] = useState(false);

  const { showToast } = useToast();

  const loadData = async (rangeDays = days) => {
    setLoading(true);
    try {
      const [ov, wk, mh, rep, hist, logs] = await Promise.all([
        progressService.overview(rangeDays),
        progressService.weekly(),
        moodService.history(rangeDays),
        reportService.getMyLatestReport().catch(() => null),
        reportService.getMyReportHistory().catch(() => []),
        reportService.getMyReportAccessLogs().catch(() => []),
      ]);
      setOverview(ov);
      setWeekly(wk);
      setMoodHistory(mh);
      setMyReport(rep);
      setReportHistory(hist || []);
      setReportAccessLogs(logs || []);
    } catch (err) {
      showToast(getErrorMessage(err, 'Failed to load progress data.'), 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData(days);
  }, [days]);

  const toggleTrigger = (trig) => {
    setMoodForm((prev) => ({
      ...prev,
      triggers: prev.triggers.includes(trig)
        ? prev.triggers.filter((t) => t !== trig)
        : [...prev.triggers, trig],
    }));
  };

  const handleSaveMood = async (e) => {
    e.preventDefault();
    setSavingMood(true);
    try {
      const triggers = [...moodForm.triggers];
      if (moodForm.custom_trigger.trim()) {
        triggers.push(moodForm.custom_trigger.trim());
      }
      await moodService.logMood({
        mood_label: moodForm.mood_label,
        mood_score: Number(moodForm.mood_score),
        energy_level: Number(moodForm.energy_level),
        journal_text: moodForm.journal_text.trim() || null,
        triggers,
      });
      showToast('Mood entry saved.', 'success');
      setShowMoodModal(false);
      setSearchParams({});
      setMoodForm({
        mood_label: 'Calm',
        mood_score: 6,
        energy_level: 6,
        journal_text: '',
        triggers: [],
        custom_trigger: '',
      });
      await loadData(days);
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not save mood entry.'), 'error');
    } finally {
      setSavingMood(false);
    }
  };

  const handlePlanStatus = async (planId, status) => {
    try {
      await exerciseService.updatePlan(planId, status);
      showToast(`Activity marked as ${status}.`, 'success');
      await loadData(days);
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not update activity status.'), 'error');
    }
  };

  const handleSyncReport = async () => {
    setLoadingReport(true);
    try {
      const [rep, hist, logs] = await Promise.all([
        reportService.getMyLatestReport(),
        reportService.getMyReportHistory(),
        reportService.getMyReportAccessLogs(),
      ]);
      setMyReport(rep);
      setReportHistory(hist || []);
      setReportAccessLogs(logs || []);
      showToast('Mental health report synced with latest records.', 'success');
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not sync mental health report.'), 'error');
    } finally {
      setLoadingReport(false);
    }
  };

  const handleDownloadPdf = async () => {
    setDownloadingPdf(true);
    try {
      await reportService.downloadMyLatestReportPdf();
      showToast('Mental health report PDF downloaded.', 'success');
      const logs = await reportService.getMyReportAccessLogs().catch(() => []);
      setReportAccessLogs(logs || []);
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not download PDF report.'), 'error');
    } finally {
      setDownloadingPdf(false);
    }
  };

  return (
    <AppShell
      title="Mood & Progress"
      description="Track daily emotions, triggers, screening trends, and completed CBT exercises."
      headerActions={
        <Button size="sm" variant="sage" onClick={() => setShowMoodModal(true)}>
          <Plus className="h-4 w-4" />
          <span>Log Mood</span>
        </Button>
      }
    >
      {/* Mood Modal */}
      {showMoodModal && (
        <div className="fixed inset-0 z-50 bg-black/35 backdrop-blur-[1px] flex items-center justify-center p-4">
          <Card className="max-w-lg w-full max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-lg font-bold text-[#222629]">Log Current Mood</h2>
              <button
                type="button"
                onClick={() => {
                  setShowMoodModal(false);
                  setSearchParams({});
                }}
                className="p-1 rounded-lg text-[#5A626A] hover:bg-[#FAF9F6]"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={handleSaveMood} className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-[#222629] mb-1.5">
                  How would you describe your mood?
                </label>
                <div className="flex flex-wrap gap-2">
                  {MOOD_OPTIONS.map((label) => (
                    <button
                      key={label}
                      type="button"
                      onClick={() => setMoodForm((p) => ({ ...p, mood_label: label }))}
                      className={`px-3 py-1.5 rounded-xl text-xs font-medium border cursor-pointer transition-colors ${
                        moodForm.mood_label === label
                          ? 'bg-[#65558F] text-white border-[#65558F]'
                          : 'bg-[#FAF9F6] text-[#222629] border-[#E5E1D8] hover:bg-[#F5F3FC]'
                      }`}
                    >
                      {label}
                    </button>
                  ))}
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-medium text-[#222629] mb-1">
                    Mood Rating: <strong>{moodForm.mood_score}/10</strong>
                  </label>
                  <input
                    type="range"
                    min={1}
                    max={10}
                    value={moodForm.mood_score}
                    onChange={(e) =>
                      setMoodForm((p) => ({ ...p, mood_score: Number(e.target.value) }))
                    }
                    className="w-full accent-[#65558F]"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-[#222629] mb-1">
                    Energy Level: <strong>{moodForm.energy_level}/10</strong>
                  </label>
                  <input
                    type="range"
                    min={1}
                    max={10}
                    value={moodForm.energy_level}
                    onChange={(e) =>
                      setMoodForm((p) => ({ ...p, energy_level: Number(e.target.value) }))
                    }
                    className="w-full accent-[#446554]"
                  />
                </div>
              </div>

              <div>
                <label className="block text-sm font-medium text-[#222629] mb-1.5">
                  Possible Triggers (Optional)
                </label>
                <div className="flex flex-wrap gap-1.5 mb-2">
                  {COMMON_TRIGGERS.map((t) => {
                    const active = moodForm.triggers.includes(t);
                    return (
                      <button
                        key={t}
                        type="button"
                        onClick={() => toggleTrigger(t)}
                        className={`px-2.5 py-1 rounded-full text-xs border cursor-pointer ${
                          active
                            ? 'bg-[#F0F5F2] text-[#375345] border-[#446554] font-semibold'
                            : 'bg-white text-[#5A626A] border-[#E5E1D8]'
                        }`}
                      >
                        {t}
                      </button>
                    );
                  })}
                </div>
                <input
                  type="text"
                  value={moodForm.custom_trigger}
                  onChange={(e) =>
                    setMoodForm((p) => ({ ...p, custom_trigger: e.target.value }))
                  }
                  placeholder="Add another trigger (optional)"
                  className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3 py-2 text-sm"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-[#222629] mb-1">
                  Journal Note (Optional)
                </label>
                <textarea
                  rows={3}
                  value={moodForm.journal_text}
                  onChange={(e) =>
                    setMoodForm((p) => ({ ...p, journal_text: e.target.value }))
                  }
                  placeholder="Any thoughts or context you want to remember..."
                  className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3 py-2 text-sm"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <Button
                  variant="outline"
                  onClick={() => {
                    setShowMoodModal(false);
                    setSearchParams({});
                  }}
                >
                  Cancel
                </Button>
                <Button type="submit" variant="sage" disabled={savingMood}>
                  {savingMood ? 'Saving...' : 'Save Mood Entry'}
                </Button>
              </div>
            </form>
          </Card>
        </div>
      )}

      {loading ? (
        <LoadingSpinner label="Loading progress charts and records..." />
      ) : (
        <div className="space-y-6">
          {/* Range Selector & Weekly Summary */}
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              {[7, 30, 90].map((d) => (
                <button
                  key={d}
                  type="button"
                  onClick={() => setDays(d)}
                  className={`px-3.5 py-1.5 rounded-xl text-xs font-semibold border cursor-pointer transition-colors ${
                    days === d
                      ? 'bg-[#65558F] text-white border-[#65558F]'
                      : 'bg-white text-[#5A626A] border-[#E5E1D8]'
                  }`}
                >
                  Last {d} days
                </button>
              ))}
            </div>
            {weekly && (
              <span className="text-xs text-[#5A626A]">
                Weekly window: {weekly.period_start} to {weekly.period_end}
              </span>
            )}
          </div>

          {/* Weekly Summary Cards */}
          {weekly && (
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
              <Card padding="p-4">
                <p className="text-xs text-[#5A626A]">Mood Check-ins (7d)</p>
                <p className="text-2xl font-bold text-[#222629] mt-1">
                  {weekly.mood_entries_count}
                </p>
                <p className="text-[11px] text-[#5A626A] mt-0.5">
                  {weekly.average_mood_score !== null
                    ? `Avg: ${weekly.average_mood_score}/10`
                    : 'No entries this week'}
                </p>
              </Card>
              <Card padding="p-4">
                <p className="text-xs text-[#5A626A]">Exercises Done (7d)</p>
                <p className="text-2xl font-bold text-[#222629] mt-1">
                  {weekly.exercises_completed_count}
                </p>
                <p className="text-[11px] text-[#5A626A] mt-0.5">Completed CBT sessions</p>
              </Card>
              <Card padding="p-4">
                <p className="text-xs text-[#5A626A]">Screenings (7d)</p>
                <p className="text-2xl font-bold text-[#222629] mt-1">
                  {weekly.assessments_completed_count}
                </p>
                <p className="text-[11px] text-[#5A626A] mt-0.5">PHQ-9 / GAD-7 completed</p>
              </Card>
              <Card padding="p-4">
                <p className="text-xs text-[#5A626A]">Top Triggers (7d)</p>
                {weekly.top_triggers.length > 0 ? (
                  <div className="flex flex-wrap gap-1 mt-2">
                    {weekly.top_triggers.slice(0, 3).map((t) => (
                      <Badge key={t.trigger} tone="neutral">
                        {t.trigger} ({t.count})
                      </Badge>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-[#5A626A] mt-2">None recorded this week</p>
                )}
              </Card>
            </div>
          )}

          {/* Observations */}
          {overview?.observations?.length > 0 && (
            <Card className="bg-[#F5F3FC]/60 border-[#D7CCE9]" padding="p-4">
              <div className="flex items-start gap-3">
                <Sparkles className="h-5 w-5 text-[#65558F] shrink-0 mt-0.5" />
                <div className="space-y-1 text-sm text-[#352C4D]">
                  <p className="font-semibold">Observations from Your Records</p>
                  <ul className="list-disc list-inside text-xs sm:text-sm space-y-0.5">
                    {overview.observations.map((obs, idx) => (
                      <li key={idx}>{obs}</li>
                    ))}
                  </ul>
                </div>
              </div>
            </Card>
          )}

          {/* Charts */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card>
              <h3 className="text-base font-semibold text-[#222629] mb-1">Mood Trend Chart</h3>
              <p className="text-xs text-[#5A626A] mb-4">
                Mood &amp; energy scores recorded over the last {days} days
              </p>
              {overview?.mood_trend?.length > 0 ? (
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={overview.mood_trend}>
                      <defs>
                        <linearGradient id="progMood" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="5%" stopColor="#65558F" stopOpacity={0.35} />
                          <stop offset="95%" stopColor="#65558F" stopOpacity={0.02} />
                        </linearGradient>
                      </defs>
                      <CartesianGrid strokeDasharray="3 3" stroke="#EFECE6" />
                      <XAxis dataKey="date" tick={{ fontSize: 11, fill: '#5A626A' }} />
                      <YAxis domain={[1, 10]} tick={{ fontSize: 11, fill: '#5A626A' }} />
                      <Tooltip />
                      <Area
                        type="monotone"
                        dataKey="mood_score"
                        name="Mood (1-10)"
                        stroke="#65558F"
                        strokeWidth={2}
                        fill="url(#progMood)"
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <EmptyState
                  icon={Smile}
                  title="No mood records in this range"
                  description="Log a mood check-in to start building your mood chart."
                  action={
                    <Button size="sm" variant="sage" onClick={() => setShowMoodModal(true)}>
                      Log Mood Now
                    </Button>
                  }
                />
              )}
            </Card>

            <Card>
              <h3 className="text-base font-semibold text-[#222629] mb-1">
                Screening Score History
              </h3>
              <p className="text-xs text-[#5A626A] mb-4">
                Completed PHQ-9 (0–27) and GAD-7 (0–21) scores
              </p>
              {overview?.screening_history?.length > 0 ? (
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={overview.screening_history}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#EFECE6" />
                      <XAxis dataKey="date" tick={{ fontSize: 11, fill: '#5A626A' }} />
                      <YAxis domain={[0, 27]} tick={{ fontSize: 11, fill: '#5A626A' }} />
                      <Tooltip />
                      <Bar
                        dataKey="total_score"
                        name="Total Score"
                        fill="#597E6B"
                        radius={[6, 6, 0, 0]}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <EmptyState
                  icon={Activity}
                  title="No completed screenings yet"
                  description="Completed PHQ-9 and GAD-7 scores will appear here over time."
                />
              )}
            </Card>
          </div>

          {/* Activity Plans & Mood History */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card>
              <h3 className="text-base font-semibold text-[#222629] mb-1">
                Behavioral Activity Plans
              </h3>
              <p className="text-xs text-[#5A626A] mb-4">
                Activities scheduled through Behavioral Activation exercises
              </p>
              {overview?.activity_plans?.length > 0 ? (
                <div className="space-y-2.5">
                  {overview.activity_plans.map((plan) => (
                    <div
                      key={plan.id}
                      className="p-3.5 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8] flex items-center justify-between gap-3"
                    >
                      <div>
                        <p className="text-sm font-semibold text-[#222629]">{plan.activity_name}</p>
                        {plan.planned_date && (
                          <p className="text-xs text-[#5A626A] inline-flex items-center gap-1 mt-0.5">
                            <Calendar className="h-3 w-3" />
                            Planned: {plan.planned_date}
                          </p>
                        )}
                      </div>
                      <div className="flex items-center gap-2">
                        <Badge
                          tone={
                            plan.status === 'completed'
                              ? 'sage'
                              : plan.status === 'skipped'
                              ? 'neutral'
                              : 'amber'
                          }
                        >
                          {plan.status}
                        </Badge>
                        {plan.status !== 'completed' && (
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => handlePlanStatus(plan.id, 'completed')}
                          >
                            <CheckCircle2 className="h-3.5 w-3.5" />
                            Done
                          </Button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-sm text-[#5A626A]">
                  No behavioral activation plans scheduled yet.
                </p>
              )}
            </Card>

            <Card>
              <h3 className="text-base font-semibold text-[#222629] mb-1">Mood History Log</h3>
              <p className="text-xs text-[#5A626A] mb-4">
                Detailed check-ins from the last {days} days
              </p>
              {moodHistory.length > 0 ? (
                <div className="space-y-2.5 max-h-80 overflow-y-auto pr-1">
                  {moodHistory.map((m) => (
                    <div
                      key={m.id}
                      className="p-3.5 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8] space-y-1.5"
                    >
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-2">
                          <Badge tone="lavender">{m.mood_label}</Badge>
                          <span className="text-xs font-semibold text-[#222629]">
                            Mood {m.mood_score}/10
                          </span>
                          {m.energy_level && (
                            <span className="text-xs text-[#5A626A]">
                              · Energy {m.energy_level}/10
                            </span>
                          )}
                        </div>
                        <span className="text-[11px] text-[#5A626A]">
                          {formatDate(m.recorded_at)}
                        </span>
                      </div>
                      {m.journal_text && (
                        <p className="text-xs text-[#4C535A] leading-relaxed">{m.journal_text}</p>
                      )}
                      {m.triggers?.length > 0 && (
                        <div className="flex flex-wrap gap-1">
                          {m.triggers.map((t, i) => (
                            <span
                              key={i}
                              className="text-[10px] px-2 py-0.5 rounded-full bg-white border border-[#E5E1D8] text-[#5A626A]"
                            >
                              {t}
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-sm text-[#5A626A]">No mood logs recorded in this period.</p>
              )}
            </Card>
          </div>

          {/* Automated Mental Health Screening Report & PDF */}
          <Card className="space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <FileText className="h-5 w-5 text-[#65558F]" />
                  <h3 className="text-base font-semibold text-[#222629]">
                    Automated Mental Health Screening Report
                  </h3>
                  {myReport && (
                    <Badge tone="lavender">
                      {myReport.report_code} &middot; v{myReport.version}
                    </Badge>
                  )}
                </div>
                <p className="text-xs text-[#5A626A] mt-0.5">
                  Automatically compiled from your actual screenings, mood check-ins, CBT
                  exercises, and approved summaries. Non-diagnostic.
                </p>
              </div>
              <div className="flex flex-wrap gap-2 shrink-0">
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => setShowFullReport((prev) => !prev)}
                  disabled={!myReport}
                >
                  <FileText className="h-4 w-4" />
                  <span>{showFullReport ? 'Hide Report' : 'View Full Report'}</span>
                </Button>
                <Button
                  size="sm"
                  variant="primary"
                  onClick={handleDownloadPdf}
                  disabled={downloadingPdf || !myReport}
                >
                  <Download className="h-4 w-4" />
                  <span>{downloadingPdf ? 'Preparing PDF...' : 'Download PDF'}</span>
                </Button>
              </div>
            </div>

            {showFullReport && myReport && (
              <div className="pt-2">
                <MentalHealthReportView
                  report={myReport}
                  onDownloadPdf={handleDownloadPdf}
                  downloadingPdf={downloadingPdf}
                  onRefresh={handleSyncReport}
                  refreshing={loadingReport}
                />
              </div>
            )}

            {(reportHistory.length > 0 || reportAccessLogs.length > 0) && (
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 pt-2 border-t border-[#E5E1D8]">
                <div>
                  <p className="text-xs font-semibold text-[#222629] flex items-center gap-1.5 mb-2">
                    <History className="h-3.5 w-3.5 text-[#65558F]" />
                    <span>Generated Report Versions ({reportHistory.length})</span>
                  </p>
                  <div className="space-y-1.5 max-h-40 overflow-y-auto pr-1">
                    {reportHistory.slice(0, 6).map((item) => (
                      <div
                        key={item.id}
                        className="flex items-center justify-between text-xs px-3 py-2 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8]"
                      >
                        <span className="font-medium text-[#222629]">
                          v{item.version} &middot; {item.report_code}
                        </span>
                        <span className="text-[11px] text-[#5A626A]">
                          {formatDateTime(item.generated_at)}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>

                <div>
                  <p className="text-xs font-semibold text-[#222629] flex items-center gap-1.5 mb-2">
                    <ShieldCheck className="h-3.5 w-3.5 text-[#446554]" />
                    <span>Recent Report Access Log ({reportAccessLogs.length})</span>
                  </p>
                  <div className="space-y-1.5 max-h-40 overflow-y-auto pr-1">
                    {reportAccessLogs.slice(0, 6).map((log) => (
                      <div
                        key={log.id}
                        className="flex items-center justify-between text-xs px-3 py-2 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8]"
                      >
                        <span className="text-[#222629] truncate">
                          {log.accessor_name || log.accessor_role} &middot;{' '}
                          {log.access_type.replace('_', ' ')}
                        </span>
                        <Badge tone={log.authorized ? 'sage' : 'rose'}>
                          {log.authorized ? 'Authorized' : 'Blocked'}
                        </Badge>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}
          </Card>
        </div>
      )}
    </AppShell>
  );
}
