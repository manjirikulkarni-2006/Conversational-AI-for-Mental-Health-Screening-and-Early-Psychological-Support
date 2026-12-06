import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  ClipboardCheck,
  Clock,
  Info,
} from 'lucide-react';
import { AppShell } from '../components/layout/AppShell';
import { Badge, Button, Card, EmptyState, LoadingSpinner } from '../components/common/UI';
import { assessmentService } from '../services/assessmentService';
import { getErrorMessage } from '../services/api';
import { useToast } from '../context/ToastContext';
import { formatDateTime } from '../utils/dateTime';
export default function Assessments() {
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(true);
  const [startingType, setStartingType] = useState(null);
  const [searchParams] = useSearchParams();

  const navigate = useNavigate();
  const { showToast } = useToast();

  const loadHistory = async () => {
    setLoading(true);
    try {
      const list = await assessmentService.history();
      setHistory(list);
    } catch (err) {
      showToast(getErrorMessage(err, 'Failed to load screening history.'), 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadHistory();
  }, []);

  const handleStart = async (type) => {
    setStartingType(type);
    try {
      const session = await assessmentService.start(type);
      navigate(`/assessments/${session.id}`);
    } catch (err) {
      showToast(getErrorMessage(err, `Could not start ${type} screening.`), 'error');
      setStartingType(null);
    }
  };

  useEffect(() => {
    const startParam = searchParams.get('start');
    if (startParam === 'PHQ-9' || startParam === 'GAD-7') {
      handleStart(startParam);
    }
  }, [searchParams]);

  return (
    <AppShell
      title="Mental Health Screenings"
      description="Standardized PHQ-9 and GAD-7 preliminary symptom check-ins."
    >
      <div className="space-y-6">
        {/* Non-diagnostic Notice */}
        <Card className="bg-[#F5F3FC]/70 border-[#D7CCE9]" padding="p-4">
          <div className="flex items-start gap-3">
            <Info className="h-5 w-5 text-[#65558F] shrink-0 mt-0.5" />
            <div className="text-xs sm:text-sm text-[#352C4D] leading-relaxed">
              <strong>Screening Disclaimer:</strong> The PHQ-9 and GAD-7 are validated preliminary
              screening instruments, <strong>not</strong> medical or psychiatric diagnostic tools.
              They help you reflect on symptoms over the last 2 weeks and share structured
              information with a qualified healthcare or mental health professional.
            </div>
          </div>
        </Card>

        {/* Screening Launch Cards */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <Card className="flex flex-col justify-between">
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <Badge tone="lavender">PHQ-9 · 9 Questions</Badge>
                <span className="text-xs text-[#5A626A]">~3 minutes</span>
              </div>
              <h2 className="text-xl font-bold text-[#222629]">
                Patient Health Questionnaire (PHQ-9)
              </h2>
              <p className="text-sm text-[#5A626A] leading-relaxed">
                Screens for the frequency of low mood, sleep changes, energy, concentration, and
                self-harm thoughts over the past 2 weeks (score range 0–27).
              </p>
            </div>
            <div className="mt-5 pt-4 border-t border-[#F6F3EC]">
              <Button
                onClick={() => handleStart('PHQ-9')}
                disabled={startingType !== null}
                className="w-full sm:w-auto"
              >
                <span>{startingType === 'PHQ-9' ? 'Starting PHQ-9...' : 'Start PHQ-9 Screening'}</span>
                <ArrowRight className="h-4 w-4" />
              </Button>
            </div>
          </Card>

          <Card className="flex flex-col justify-between">
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <Badge tone="sage">GAD-7 · 7 Questions</Badge>
                <span className="text-xs text-[#5A626A]">~2 minutes</span>
              </div>
              <h2 className="text-xl font-bold text-[#222629]">
                Generalized Anxiety Disorder Scale (GAD-7)
              </h2>
              <p className="text-sm text-[#5A626A] leading-relaxed">
                Screens for the frequency of nervousness, uncontrollable worry, restlessness, and
                irritability over the past 2 weeks (score range 0–21).
              </p>
            </div>
            <div className="mt-5 pt-4 border-t border-[#F6F3EC]">
              <Button
                variant="sage"
                onClick={() => handleStart('GAD-7')}
                disabled={startingType !== null}
                className="w-full sm:w-auto"
              >
                <span>{startingType === 'GAD-7' ? 'Starting GAD-7...' : 'Start GAD-7 Screening'}</span>
                <ArrowRight className="h-4 w-4" />
              </Button>
            </div>
          </Card>
        </div>

        {/* History */}
        <Card>
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="text-base font-semibold text-[#222629]">Previous Assessments</h3>
              <p className="text-xs text-[#5A626A]">
                View your completed screenings or resume any in-progress session.
              </p>
            </div>
          </div>

          {loading ? (
            <LoadingSpinner label="Loading screening history..." className="py-8" />
          ) : history.length === 0 ? (
            <EmptyState
              icon={ClipboardCheck}
              title="No screenings taken yet"
              description="Choose PHQ-9 or GAD-7 above whenever you want a structured check-in."
            />
          ) : (
            <div className="space-y-3">
              {history.map((item) => {
                const isDone = item.status === 'completed';
                return (
                  <Link
                    key={item.id}
                    to={`/assessments/${item.id}`}
                    className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 p-4 rounded-xl bg-[#FAF9F6] hover:bg-[#F5F3FC]/60 border border-[#E5E1D8] transition-colors"
                  >
                    <div className="flex items-start gap-3">
                      <div
                        className={`h-9 w-9 rounded-xl flex items-center justify-center shrink-0 ${isDone
                            ? 'bg-[#F0F5F2] text-[#446554]'
                            : 'bg-amber-50 text-amber-700'
                          }`}
                      >
                        {isDone ? (
                          <CheckCircle2 className="h-4.5 w-4.5" />
                        ) : (
                          <Clock className="h-4.5 w-4.5" />
                        )}
                      </div>
                      <div>
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="text-sm font-semibold text-[#222629]">
                            {item.assessment_type}
                          </span>
                          {isDone ? (
                            <Badge tone={item.assessment_type === 'PHQ-9' ? 'lavender' : 'sage'}>
                              Score: {item.total_score} · {item.severity_level}
                            </Badge>
                          ) : (
                            <Badge tone="amber">In Progress</Badge>
                          )}
                          {item.item9_flagged && (
                            <Badge tone="rose">
                              <AlertCircle className="h-3 w-3" />
                              Safety check noted
                            </Badge>
                          )}
                        </div>
                        <p className="text-xs text-[#5A626A] mt-1">
                          {isDone && item.completed_at
                            ? `Completed ${formatDateTime(item.completed_at)}`
                            : `Started ${formatDateTime(item.started_at)}`}
                        </p>
                      </div>
                    </div>

                    <span className="text-xs font-semibold text-[#65558F] inline-flex items-center gap-1 shrink-0">
                      <span>{isDone ? 'View Result' : 'Resume'}</span>
                      <ArrowRight className="h-3.5 w-3.5" />
                    </span>
                  </Link>
                );
              })}
            </div>
          )}
        </Card>
      </div>
    </AppShell>
  );
}
