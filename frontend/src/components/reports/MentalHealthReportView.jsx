import React from 'react';
import {
  Activity,
  AlertTriangle,
  Brain,
  CheckCircle2,
  ClipboardCheck,
  Download,
  FileText,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  User,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Badge, Button, Card } from '../common/UI';
import { formatDate, formatDateTime } from '../../utils/dateTime';

export function MentalHealthReportView({
  report,
  onDownloadPdf,
  downloadingPdf = false,
  onRefresh,
  refreshing = false,
}) {
  if (!report?.report_data) return null;

  const data = report.report_data;
  const meta = data.report_meta || {};
  const patient = data.patient_details || {};
  const screening = data.screening_summary || {};
  const assessments = data.assessment_history || [];
  const mood = data.mood_analysis || {};
  const chatbot = data.chatbot_screening_summaries || {};
  const progress = data.progress_history || {};
  const exerciseSummary = progress.exercise_summary || {};

  const moodChartData = [...(mood.recent_entries || [])]
    .reverse()
    .map((m) => ({
      date: formatDate(m.recorded_at),
      mood_score: m.mood_score,
      mood_label: m.mood_label,
    }));

  return (
    <div className="space-y-5">
      {/* Header & PDF Download */}
      <Card className="bg-gradient-to-r from-[#F5F3FC] via-white to-[#F0F5F2] border-[#D7CCE9]">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone="lavender">
                <FileText className="h-3 w-3" />
                <span>{report.report_code}</span>
              </Badge>
              <Badge tone="sage">v{report.version}</Badge>
              <Badge tone="neutral">Non-Diagnostic Screening Report</Badge>
            </div>
            <h3 className="text-lg font-bold text-[#222629]">
              Automated Mental Health Screening Report
            </h3>
            <p className="text-xs text-[#5A626A]">
              Patient: <strong className="text-[#222629]">{patient.full_name}</strong> (#
              {patient.patient_id}) &bull; Generated {formatDateTime(report.generated_at)}
            </p>
          </div>

          <div className="flex flex-wrap gap-2 shrink-0">
            {onRefresh && (
              <Button size="sm" variant="outline" onClick={onRefresh} disabled={refreshing}>
                <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? 'animate-spin' : ''}`} />
                <span>{refreshing ? 'Refreshing...' : 'Sync Report'}</span>
              </Button>
            )}
            {onDownloadPdf && (
              <Button size="sm" variant="primary" onClick={onDownloadPdf} disabled={downloadingPdf}>
                <Download className="h-4 w-4" />
                <span>{downloadingPdf ? 'Preparing PDF...' : 'Download PDF Report'}</span>
              </Button>
            )}
          </div>
        </div>

        {/* Non-Diagnostic Disclaimer */}
        <div className="mt-4 rounded-xl bg-amber-50/90 border border-amber-200 p-3 flex items-start gap-2.5 text-xs text-amber-950">
          <ShieldAlert className="h-4 w-4 text-amber-700 shrink-0 mt-0.5" />
          <span>{report.disclaimer}</span>
        </div>
      </Card>

      {/* Patient Details & Screening Summary */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <Card padding="p-4" className="space-y-2">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-[#5A626A]">
            <User className="h-4 w-4 text-[#65558F]" />
            <span>Patient Details</span>
          </div>
          <p className="text-base font-bold text-[#222629]">{patient.full_name}</p>
          <p className="text-xs text-[#5A626A]">Patient ID: #{patient.patient_id}</p>
          <p className="text-xs text-[#5A626A]">
            Member since: {patient.account_created_at ? formatDate(patient.account_created_at) : 'N/A'}
          </p>
          <p className="text-[11px] text-[#5A626A]">
            Trigger: {String(meta.trigger_source || 'auto').replace(/_/g, ' ')}
          </p>
        </Card>

        <Card padding="p-4" className="space-y-2">
          <div className="flex items-center justify-between gap-2">
            <span className="text-xs font-semibold uppercase tracking-wider text-[#5A626A]">
              Latest PHQ-9 (Depression Screening)
            </span>
            {screening.any_item9_flagged && <Badge tone="rose">Item 9 Flagged</Badge>}
          </div>
          {screening.latest_phq9 ? (
            <>
              <div className="flex items-baseline gap-2">
                <span className="text-2xl font-bold text-[#222629]">
                  {screening.latest_phq9.total_score}/27
                </span>
                <Badge tone="lavender">{screening.latest_phq9.severity_level}</Badge>
              </div>
              <p className="text-[11px] text-[#5A626A]">
                Completed {formatDateTime(screening.latest_phq9.completed_at)}
              </p>
              {screening.latest_phq9.interpretation && (
                <p className="text-xs text-[#5A626A] line-clamp-2">
                  {screening.latest_phq9.interpretation}
                </p>
              )}
            </>
          ) : (
            <p className="text-xs text-[#5A626A]">No completed PHQ-9 screening recorded.</p>
          )}
        </Card>

        <Card padding="p-4" className="space-y-2">
          <span className="text-xs font-semibold uppercase tracking-wider text-[#5A626A] block">
            Latest GAD-7 (Anxiety Screening)
          </span>
          {screening.latest_gad7 ? (
            <>
              <div className="flex items-baseline gap-2">
                <span className="text-2xl font-bold text-[#222629]">
                  {screening.latest_gad7.total_score}/21
                </span>
                <Badge tone="sage">{screening.latest_gad7.severity_level}</Badge>
              </div>
              <p className="text-[11px] text-[#5A626A]">
                Completed {formatDateTime(screening.latest_gad7.completed_at)}
              </p>
              {screening.latest_gad7.interpretation && (
                <p className="text-xs text-[#5A626A] line-clamp-2">
                  {screening.latest_gad7.interpretation}
                </p>
              )}
            </>
          ) : (
            <p className="text-xs text-[#5A626A]">No completed GAD-7 screening recorded.</p>
          )}
        </Card>
      </div>

      {/* Assessment History */}
      <Card className="space-y-3">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <ClipboardCheck className="h-4.5 w-4.5 text-[#65558F]" />
            <h4 className="text-base font-semibold text-[#222629]">Assessment History</h4>
          </div>
          <Badge tone="neutral">{screening.total_completed || 0} completed</Badge>
        </div>

        {assessments.length === 0 ? (
          <p className="text-xs text-[#5A626A]">
            No completed PHQ-9 or GAD-7 assessments recorded yet.
          </p>
        ) : (
          <div className="space-y-2.5">
            {assessments.map((a) => (
              <div
                key={a.id}
                className="p-3.5 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8] space-y-1.5"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-sm font-semibold text-[#222629]">
                      {a.assessment_type} &middot; Score {a.total_score}/
                      {a.assessment_type === 'PHQ-9' ? 27 : 21}
                    </span>
                    <Badge tone="lavender">{a.severity_level}</Badge>
                    {a.item9_flagged && (
                      <Badge tone="rose">
                        <AlertTriangle className="h-3 w-3" />
                        <span>PHQ-9 Item 9 Flagged</span>
                      </Badge>
                    )}
                  </div>
                  <span className="text-[11px] text-[#5A626A]">
                    {a.completed_at ? formatDateTime(a.completed_at) : 'Recently'}
                  </span>
                </div>
                {a.interpretation && (
                  <p className="text-xs text-[#5A626A]">{a.interpretation}</p>
                )}
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* Mood Tracking Analysis */}
      <Card className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Activity className="h-4.5 w-4.5 text-[#446554]" />
            <h4 className="text-base font-semibold text-[#222629]">Mood Tracking Analysis</h4>
          </div>
          <Badge tone="sage">{mood.total_entries || 0} total check-ins</Badge>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
          <div className="p-3 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8]">
            <p className="text-[#5A626A]">30-Day Avg Mood</p>
            <p className="text-lg font-bold text-[#222629] mt-0.5">
              {mood.average_score_30d !== null && mood.average_score_30d !== undefined
                ? `${mood.average_score_30d}/10`
                : 'N/A'}
            </p>
          </div>
          <div className="p-3 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8]">
            <p className="text-[#5A626A]">All-Time Avg</p>
            <p className="text-lg font-bold text-[#222629] mt-0.5">
              {mood.average_score_all_time !== null && mood.average_score_all_time !== undefined
                ? `${mood.average_score_all_time}/10`
                : 'N/A'}
            </p>
          </div>
          <div className="p-3 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8]">
            <p className="text-[#5A626A]">30-Day Range</p>
            <p className="text-lg font-bold text-[#222629] mt-0.5">
              {mood.entries_last_30d > 0
                ? `${mood.min_score_30d} – ${mood.max_score_30d}`
                : 'N/A'}
            </p>
          </div>
          <div className="p-3 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8]">
            <p className="text-[#5A626A]">Avg Energy (30d)</p>
            <p className="text-lg font-bold text-[#222629] mt-0.5">
              {mood.average_energy_30d !== null && mood.average_energy_30d !== undefined
                ? `${mood.average_energy_30d}/10`
                : 'N/A'}
            </p>
          </div>
        </div>

        {mood.top_triggers?.length > 0 && (
          <div className="flex flex-wrap items-center gap-1.5 text-xs">
            <span className="font-semibold text-[#222629] mr-1">Top Triggers:</span>
            {mood.top_triggers.map((t) => (
              <Badge key={t.trigger} tone="neutral">
                {t.trigger} ({t.count})
              </Badge>
            ))}
          </div>
        )}

        {moodChartData.length >= 2 && (
          <div className="h-48 w-full pt-1">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={moodChartData}>
                <defs>
                  <linearGradient id="reportMoodFill" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#446554" stopOpacity={0.35} />
                    <stop offset="95%" stopColor="#446554" stopOpacity={0.02} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#EFECE6" />
                <XAxis dataKey="date" tick={{ fontSize: 11, fill: '#5A626A' }} />
                <YAxis domain={[1, 10]} tick={{ fontSize: 11, fill: '#5A626A' }} />
                <Tooltip />
                <Area
                  type="monotone"
                  dataKey="mood_score"
                  name="Mood Score"
                  stroke="#446554"
                  strokeWidth={2}
                  fill="url(#reportMoodFill)"
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        )}

        {mood.recent_entries?.length > 0 ? (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
            {mood.recent_entries.slice(0, 8).map((m) => (
              <div
                key={m.id}
                className="p-2.5 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8] flex items-center justify-between text-xs"
              >
                <div>
                  <span className="font-semibold text-[#222629]">{m.mood_label}</span>
                  <p className="text-[11px] text-[#5A626A]">{formatDateTime(m.recorded_at)}</p>
                </div>
                <Badge tone="sage">{m.mood_score}/10</Badge>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-xs text-[#5A626A]">No mood check-ins recorded yet.</p>
        )}
      </Card>

      {/* Chatbot Screening Summaries & Progress Reports */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <Card className="space-y-3">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Brain className="h-4.5 w-4.5 text-[#65558F]" />
              <h4 className="text-base font-semibold text-[#222629]">
                Chatbot Screening Summaries
              </h4>
            </div>
            <Badge tone={chatbot.memory_consent_enabled ? 'sage' : 'neutral'}>
              {chatbot.memory_consent_enabled ? 'Memory Enabled' : 'Memory Off'}
            </Badge>
          </div>

          <div className="flex flex-wrap gap-3 text-xs text-[#5A626A]">
            <span>
              AI Chat Sessions: <strong className="text-[#222629]">{chatbot.total_conversations || 0}</strong>
            </span>
            <span>
              Safety Flags: <strong className="text-[#222629]">{chatbot.safety_triggered_count || 0}</strong>
            </span>
          </div>

          {chatbot.identified_themes?.length > 0 && (
            <div className="flex flex-wrap gap-1.5">
              {chatbot.identified_themes.map((th) => (
                <Badge key={th} tone="lavender">
                  {th}
                </Badge>
              ))}
            </div>
          )}

          {chatbot.approved_summaries?.length > 0 ? (
            <div className="space-y-2">
              {chatbot.approved_summaries.map((mem) => (
                <div
                  key={mem.id}
                  className="p-3 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8] text-xs space-y-1"
                >
                  <p className="text-[#222629]">{mem.summary}</p>
                  <p className="text-[11px] text-[#5A626A]">{formatDate(mem.updated_at)}</p>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-[#5A626A] bg-[#FAF9F6] p-3 rounded-xl border border-[#E5E1D8]">
              {chatbot.notice}
            </p>
          )}
        </Card>

        <Card className="space-y-3">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Sparkles className="h-4.5 w-4.5 text-[#446554]" />
              <h4 className="text-base font-semibold text-[#222629]">Progress Reports</h4>
            </div>
            <Badge tone="sage">{exerciseSummary.completed || 0} CBT completed</Badge>
          </div>

          <div className="grid grid-cols-3 gap-2 text-xs">
            <div className="p-2.5 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8]">
              <p className="text-[#5A626A]">CBT Started</p>
              <p className="text-base font-bold text-[#222629]">{exerciseSummary.total || 0}</p>
            </div>
            <div className="p-2.5 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8]">
              <p className="text-[#5A626A]">Completed</p>
              <p className="text-base font-bold text-[#446554]">{exerciseSummary.completed || 0}</p>
            </div>
            <div className="p-2.5 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8]">
              <p className="text-[#5A626A]">Action Plans</p>
              <p className="text-base font-bold text-[#65558F]">
                {progress.activity_plans?.length || 0}
              </p>
            </div>
          </div>

          {progress.observations?.length > 0 && (
            <ul className="space-y-1.5 text-xs text-[#222629]">
              {progress.observations.map((obs, idx) => (
                <li key={idx} className="flex items-start gap-2">
                  <CheckCircle2 className="h-3.5 w-3.5 text-[#446554] shrink-0 mt-0.5" />
                  <span>{obs}</span>
                </li>
              ))}
            </ul>
          )}

          {progress.recent_exercises?.length > 0 && (
            <div className="space-y-1.5 pt-1">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-[#5A626A]">
                Recent CBT Sessions
              </p>
              {progress.recent_exercises.slice(0, 5).map((ex) => (
                <div
                  key={ex.id}
                  className="flex items-center justify-between text-xs px-3 py-2 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8]"
                >
                  <span className="font-medium text-[#222629] truncate">{ex.title}</span>
                  <Badge tone={ex.status === 'completed' ? 'sage' : 'neutral'}>
                    {ex.status.replace('_', ' ')}
                  </Badge>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
