import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  ClipboardCheck,
  Info,
} from 'lucide-react';
import { AppShell } from '../components/layout/AppShell';
import { Badge, Button, Card, LoadingSpinner } from '../components/common/UI';
import { CrisisBanner } from '../components/common/CrisisBanner';
import { assessmentService } from '../services/assessmentService';
import { getErrorMessage } from '../services/api';
import { useToast } from '../context/ToastContext';

export default function AssessmentSession() {
  const { id } = useParams();
  const [assessment, setAssessment] = useState(null);
  const [currentStep, setCurrentStep] = useState(0);
  const [reviewMode, setReviewMode] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  const { showToast } = useToast();

  const loadAssessment = async () => {
    setLoading(true);
    setError('');
    try {
      const data = await assessmentService.getById(id);
      setAssessment(data);
      if (data.status !== 'completed' && data.questions?.length) {
        const answeredIndices = new Set((data.responses || []).map((r) => r.question_index));
        const firstUnanswered = data.questions.findIndex((q) => !answeredIndices.has(q.index));
        if (firstUnanswered === -1) {
          setReviewMode(true);
          setCurrentStep(data.questions.length - 1);
        } else {
          setCurrentStep(firstUnanswered);
        }
      }
    } catch (err) {
      setError(getErrorMessage(err, 'Could not load screening session.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAssessment();
  }, [id]);

  const responseMap = {};
  (assessment?.responses || []).forEach((r) => {
    responseMap[r.question_index] = r;
  });

  const handleSelectOption = async (questionIndex, value) => {
    setSaving(true);
    try {
      const updated = await assessmentService.answer(assessment.id, questionIndex, value);
      setAssessment(updated);
    } catch (err) {
      showToast(getErrorMessage(err, 'Failed to save your answer.'), 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleComplete = async () => {
    setSaving(true);
    try {
      const completed = await assessmentService.complete(assessment.id);
      setAssessment(completed);
      setReviewMode(false);
      showToast(`${completed.assessment_type} screening completed.`, 'success');
    } catch (err) {
      showToast(getErrorMessage(err, 'Please answer all questions before submitting.'), 'error');
    } finally {
      setSaving(false);
    }
  };

  return (
    <AppShell
      title={assessment ? `${assessment.assessment_type} Screening` : 'Screening Session'}
      description="Answer one standardized question at a time at your own pace."
      headerActions={
        <Link to="/assessments">
          <Button variant="outline" size="sm">
            <ArrowLeft className="h-4 w-4" />
            <span>All Screenings</span>
          </Button>
        </Link>
      }
    >
      {loading ? (
        <LoadingSpinner label="Loading screening questions..." />
      ) : error ? (
        <Card className="border-rose-200 bg-rose-50/70">
          <p className="text-sm text-rose-800">{error}</p>
        </Card>
      ) : assessment.status === 'completed' ? (
        <div className="max-w-3xl mx-auto space-y-5">
          {assessment.safety_alert?.triggered && (
            <CrisisBanner
              title="Important Safety Support Notice (PHQ-9 Item 9)"
              message={assessment.safety_alert.message}
              resources={assessment.safety_alert.resources}
            />
          )}

          <Card>
            <div className="flex items-start justify-between gap-4 flex-wrap">
              <div>
                <Badge tone="sage">Completed · {assessment.assessment_type}</Badge>
                <h2 className="text-2xl font-bold text-[#222629] mt-2">
                  Total Score: {assessment.total_score}
                  <span className="text-base font-normal text-[#5A626A]">
                    {' '}
                    / {assessment.assessment_type === 'PHQ-9' ? 27 : 21}
                  </span>
                </h2>
                <p className="text-sm font-semibold text-[#65558F] mt-1">
                  Symptom Range: {assessment.severity_level}
                </p>
              </div>
              <div className="h-12 w-12 rounded-2xl bg-[#F0F5F2] text-[#446554] flex items-center justify-center">
                <CheckCircle2 className="h-6 w-6" />
              </div>
            </div>

            <p className="mt-4 text-sm text-[#222629] leading-relaxed bg-[#FAF9F6] p-4 rounded-xl border border-[#E5E1D8]">
              {assessment.interpretation}
            </p>

            <div className="mt-4 flex items-start gap-2.5 text-xs text-[#5A626A]">
              <Info className="h-4 w-4 text-[#65558F] shrink-0 mt-0.5" />
              <p>{assessment.disclaimer}</p>
            </div>
          </Card>

          <Card>
            <h3 className="text-base font-semibold text-[#222629] mb-4">Your Recorded Responses</h3>
            <div className="space-y-2.5">
              {assessment.responses.map((resp) => (
                <div
                  key={resp.id}
                  className="p-3.5 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8] flex flex-col sm:flex-row sm:items-center justify-between gap-2"
                >
                  <p className="text-sm text-[#222629]">
                    <span className="font-semibold text-[#65558F]">Q{resp.question_index + 1}.</span>{' '}
                    {resp.question_text}
                  </p>
                  <Badge tone="neutral" className="shrink-0">
                    {resp.response_label} ({resp.response_value})
                  </Badge>
                </div>
              ))}
            </div>

            <div className="mt-5 flex flex-wrap gap-3">
              <Link to="/chat">
                <Button>Discuss Results in AI Support Chat</Button>
              </Link>
              <Link to="/assessments">
                <Button variant="outline">Back to Screenings</Button>
              </Link>
            </div>
          </Card>
        </div>
      ) : (
        <div className="max-w-2xl mx-auto space-y-5">
          {/* Independent PHQ-9 Item 9 immediate alert even before submission */}
          {assessment.item9_flagged && (
            <CrisisBanner
              title="Immediate Support Available"
              message="You indicated thoughts of being better off dead or hurting yourself on Question 9. Please consider reaching out to Tele-MANAS (14416) or Emergency Services (112) right away."
            />
          )}

          {/* Progress */}
          <Card padding="p-4">
            <div className="flex items-center justify-between text-xs font-medium text-[#5A626A] mb-2">
              <span>
                {reviewMode
                  ? 'Review & Confirm Answers'
                  : `Question ${currentStep + 1} of ${assessment.questions.length}`}
              </span>
              <span>
                {assessment.responses.length} / {assessment.questions.length} answered
              </span>
            </div>
            <div className="h-2 rounded-full bg-[#EFECE6] overflow-hidden">
              <div
                className="h-full bg-[#65558F] transition-all duration-300"
                style={{
                  width: `${
                    (assessment.responses.length / Math.max(assessment.questions.length, 1)) * 100
                  }%`,
                }}
              />
            </div>
          </Card>

          {reviewMode ? (
            <Card>
              <div className="flex items-center gap-2 mb-4">
                <ClipboardCheck className="h-5 w-5 text-[#65558F]" />
                <h2 className="text-lg font-semibold text-[#222629]">
                  Review Your {assessment.assessment_type} Answers
                </h2>
              </div>
              <div className="space-y-2.5 mb-6">
                {assessment.questions.map((q) => {
                  const ans = responseMap[q.index];
                  return (
                    <div
                      key={q.index}
                      className="p-3 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8] flex items-center justify-between gap-3"
                    >
                      <div className="text-xs sm:text-sm text-[#222629]">
                        <span className="font-semibold text-[#65558F]">Q{q.index + 1}.</span> {q.text}
                      </div>
                      <div className="flex items-center gap-2 shrink-0">
                        {ans ? (
                          <Badge tone="sage">{ans.response_label}</Badge>
                        ) : (
                          <Badge tone="rose">Unanswered</Badge>
                        )}
                        <button
                          type="button"
                          onClick={() => {
                            setReviewMode(false);
                            setCurrentStep(q.index);
                          }}
                          className="text-xs font-semibold text-[#65558F] hover:underline cursor-pointer"
                        >
                          Edit
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>

              <div className="flex items-center justify-between gap-3">
                <Button
                  variant="outline"
                  onClick={() => {
                    setReviewMode(false);
                    setCurrentStep(assessment.questions.length - 1);
                  }}
                >
                  <ArrowLeft className="h-4 w-4" />
                  <span>Back to Questions</span>
                </Button>
                <Button
                  onClick={handleComplete}
                  disabled={
                    saving || assessment.responses.length < assessment.questions.length
                  }
                >
                  <span>{saving ? 'Calculating Score...' : 'Submit & View Results'}</span>
                  <CheckCircle2 className="h-4 w-4" />
                </Button>
              </div>
            </Card>
          ) : (
            (() => {
              const question = assessment.questions[currentStep];
              const selectedValue = responseMap[question.index]?.response_value;
              const isLast = currentStep === assessment.questions.length - 1;
              return (
                <Card>
                  <p className="text-xs font-medium text-[#65558F] mb-2">
                    {assessment.timeframe_prompt}
                  </p>
                  <h2 className="text-lg sm:text-xl font-semibold text-[#222629] mb-5">
                    {question.index + 1}. {question.text}
                  </h2>

                  <div className="space-y-2.5">
                    {question.options.map((opt) => {
                      const active = selectedValue === opt.value;
                      return (
                        <button
                          key={opt.value}
                          type="button"
                          disabled={saving}
                          onClick={() => handleSelectOption(question.index, opt.value)}
                          className={`w-full text-left px-4 py-3.5 rounded-xl border transition-all flex items-center justify-between cursor-pointer ${
                            active
                              ? 'bg-[#F5F3FC] border-[#65558F] text-[#222629] ring-2 ring-[#65558F]/20'
                              : 'bg-[#FAF9F6] border-[#E5E1D8] hover:bg-white text-[#222629]'
                          }`}
                        >
                          <span className="text-sm font-medium">{opt.label}</span>
                          <span className="text-xs text-[#5A626A] font-semibold">
                            Score {opt.value}
                          </span>
                        </button>
                      );
                    })}
                  </div>

                  <div className="mt-6 flex items-center justify-between gap-3">
                    <Button
                      variant="outline"
                      disabled={currentStep === 0 || saving}
                      onClick={() => setCurrentStep((s) => Math.max(0, s - 1))}
                    >
                      <ArrowLeft className="h-4 w-4" />
                      <span>Previous</span>
                    </Button>

                    {isLast ? (
                      <Button
                        onClick={() => setReviewMode(true)}
                        disabled={selectedValue === undefined || saving}
                      >
                        <span>Review &amp; Confirm</span>
                        <ArrowRight className="h-4 w-4" />
                      </Button>
                    ) : (
                      <Button
                        onClick={() => setCurrentStep((s) => s + 1)}
                        disabled={selectedValue === undefined || saving}
                      >
                        <span>Next</span>
                        <ArrowRight className="h-4 w-4" />
                      </Button>
                    )}
                  </div>
                </Card>
              );
            })()
          )}
        </div>
      )}
    </AppShell>
  );
}
