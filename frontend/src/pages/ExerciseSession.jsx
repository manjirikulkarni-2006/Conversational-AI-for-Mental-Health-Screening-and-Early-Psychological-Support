import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import {
  ArrowLeft,
  CheckCircle2,
  Pause,
  Play,
  RotateCcw,
  Save,
  Wind,
} from 'lucide-react';
import { AppShell } from '../components/layout/AppShell';
import { Badge, Button, Card, LoadingSpinner } from '../components/common/UI';
import { exerciseService } from '../services/exerciseService';
import { getErrorMessage } from '../services/api';
import { useToast } from '../context/ToastContext';

const PHASES = [
  { name: 'Inhale slowly', seconds: 4, color: 'bg-[#65558F]' },
  { name: 'Hold gently', seconds: 4, color: 'bg-[#7B6BA8]' },
  { name: 'Exhale smoothly', seconds: 4, color: 'bg-[#446554]' },
  { name: 'Pause softly', seconds: 4, color: 'bg-[#597E6B]' },
];

function GuidedBreathingWidget({ onCyclesChange }) {
  const [running, setRunning] = useState(false);
  const [phaseIndex, setPhaseIndex] = useState(0);
  const [secondsLeft, setSecondsLeft] = useState(PHASES[0].seconds);
  const [cycles, setCycles] = useState(0);

  useEffect(() => {
    if (!running) return;
    const timer = setInterval(() => {
      setSecondsLeft((prev) => {
        if (prev > 1) return prev - 1;
        setPhaseIndex((pIdx) => {
          const next = (pIdx + 1) % PHASES.length;
          if (next === 0) {
            setCycles((c) => {
              const updated = c + 1;
              onCyclesChange?.(updated);
              return updated;
            });
          }
          setSecondsLeft(PHASES[next].seconds);
          return next;
        });
        return 0;
      });
    }, 1000);
    return () => clearInterval(timer);
  }, [running, onCyclesChange]);

  const handleReset = () => {
    setRunning(false);
    setPhaseIndex(0);
    setSecondsLeft(PHASES[0].seconds);
    setCycles(0);
    onCyclesChange?.(0);
  };

  const phase = PHASES[phaseIndex];

  return (
    <Card className="bg-gradient-to-br from-[#F5F3FC] to-[#F0F5F2] border-[#D7CCE9]">
      <div className="flex flex-col sm:flex-row items-center justify-between gap-6">
        <div className="flex items-center gap-4">
          <div
            className={`h-24 w-24 rounded-full ${phase.color} text-white flex flex-col items-center justify-center shadow-md transition-all duration-500 ${
              running && phaseIndex === 0 ? 'scale-105' : 'scale-100'
            }`}
          >
            <span className="text-2xl font-bold">{secondsLeft}s</span>
            <span className="text-[11px] opacity-90">{phase.name.split(' ')[0]}</span>
          </div>
          <div>
            <div className="flex items-center gap-2">
              <Wind className="h-4 w-4 text-[#65558F]" />
              <h3 className="text-base font-semibold text-[#222629]">Guided Box Breathing Timer</h3>
            </div>
            <p className="text-sm font-medium text-[#65558F] mt-1">{phase.name}</p>
            <p className="text-xs text-[#5A626A] mt-0.5">Completed cycles: {cycles}</p>
          </div>
        </div>

        <div className="flex items-center gap-2.5">
          <Button
            type="button"
            variant={running ? 'outline' : 'primary'}
            onClick={() => setRunning((r) => !r)}
          >
            {running ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}
            <span>{running ? 'Pause' : 'Start'}</span>
          </Button>
          <Button type="button" variant="outline" onClick={handleReset}>
            <RotateCcw className="h-4 w-4" />
            <span>Reset</span>
          </Button>
        </div>
      </div>
    </Card>
  );
}

export default function ExerciseSession() {
  const { exerciseId } = useParams();
  const [searchParams] = useSearchParams();
  const existingSessionId = searchParams.get('session');

  const [exercise, setExercise] = useState(null);
  const [sessionData, setSessionData] = useState({});
  const [feedback, setFeedback] = useState({
    helpfulness_rating: 4,
    mood_before: '',
    mood_after: '',
    feedback_notes: '',
  });
  const [startTime] = useState(() => Date.now());
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  const navigate = useNavigate();
  const { showToast } = useToast();

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      try {
        const catalog = await exerciseService.listCatalog();
        const found = catalog.find((item) => item.id === exerciseId);
        if (!found) {
          showToast('Exercise not found.', 'error');
          navigate('/exercises');
          return;
        }
        setExercise(found);

        const initial = {};
        found.fields.forEach((f) => {
          initial[f.name] = f.type === 'select' && f.options?.length ? f.options[0] : '';
        });

        if (existingSessionId) {
          const hist = await exerciseService.history();
          const prev = hist.find((s) => String(s.id) === String(existingSessionId));
          if (prev?.session_data) {
            setSessionData({ ...initial, ...prev.session_data });
          } else {
            setSessionData(initial);
          }
        } else {
          setSessionData(initial);
        }
      } catch (err) {
        showToast(getErrorMessage(err, 'Failed to load exercise.'), 'error');
      } finally {
        setLoading(false);
      }
    };
    load();
  }, [exerciseId, existingSessionId, navigate, showToast]);

  const handleFieldChange = (name, value) => {
    setSessionData((prev) => ({ ...prev, [name]: value }));
  };

  const handleSave = async (statusValue) => {
    if (!exercise) return;
    setSaving(true);
    const elapsedSeconds = Math.max(10, Math.round((Date.now() - startTime) / 1000));

    try {
      if (existingSessionId) {
        await exerciseService.updateSession(existingSessionId, {
          session_data: sessionData,
          status: statusValue,
          duration_seconds: elapsedSeconds,
          ...(statusValue === 'completed'
            ? {
                helpfulness_rating: Number(feedback.helpfulness_rating) || 4,
                mood_before: feedback.mood_before ? Number(feedback.mood_before) : null,
                mood_after: feedback.mood_after ? Number(feedback.mood_after) : null,
                feedback_notes: feedback.feedback_notes || null,
              }
            : {}),
        });
      } else {
        const created = await exerciseService.createSession({
          exercise_id: exercise.id,
          session_data: sessionData,
          status: statusValue,
          duration_seconds: elapsedSeconds,
        });
        if (statusValue === 'completed') {
          await exerciseService.updateSession(created.id, {
            helpfulness_rating: Number(feedback.helpfulness_rating) || 4,
            mood_before: feedback.mood_before ? Number(feedback.mood_before) : null,
            mood_after: feedback.mood_after ? Number(feedback.mood_after) : null,
            feedback_notes: feedback.feedback_notes || null,
          });
        }
      }

      showToast(
        statusValue === 'completed' ? 'Exercise session completed and saved!' : 'Draft saved.',
        'success'
      );
      navigate('/exercises');
    } catch (err) {
      showToast(getErrorMessage(err, 'Failed to save exercise session.'), 'error');
    } finally {
      setSaving(false);
    }
  };

  return (
    <AppShell
      title={exercise ? exercise.title : 'Exercise Session'}
      description={exercise ? exercise.description : 'Guided interactive CBT session'}
      headerActions={
        <Link to="/exercises">
          <Button variant="outline" size="sm">
            <ArrowLeft className="h-4 w-4" />
            <span>Back to Exercises</span>
          </Button>
        </Link>
      }
    >
      {loading || !exercise ? (
        <LoadingSpinner label="Preparing exercise..." />
      ) : (
        <div className="max-w-3xl mx-auto space-y-6">
          {/* Instructions */}
          <Card>
            <div className="flex items-center justify-between gap-2 mb-3">
              <Badge tone="lavender">{exercise.category.replace(/_/g, ' ')}</Badge>
              <span className="text-xs text-[#5A626A]">~{exercise.estimated_minutes} min</span>
            </div>
            <h2 className="text-base font-semibold text-[#222629] mb-2">How to Practice</h2>
            <ol className="list-decimal list-inside space-y-1.5 text-sm text-[#5A626A]">
              {exercise.instructions.map((step, i) => (
                <li key={i}>{step}</li>
              ))}
            </ol>
          </Card>

          {/* Interactive Breathing Timer for Breathing & Relaxation */}
          {exercise.category === 'breathing_relaxation' && (
            <GuidedBreathingWidget
              onCyclesChange={(count) => handleFieldChange('cycles_completed', count)}
            />
          )}

          {/* Structured Fields */}
          <Card>
            <h3 className="text-base font-semibold text-[#222629] mb-4">Your Worksheet</h3>
            <div className="space-y-4">
              {exercise.fields.map((field) => (
                <div key={field.name}>
                  <label className="block text-sm font-medium text-[#222629] mb-1.5">
                    {field.label}
                  </label>
                  {field.type === 'textarea' ? (
                    <textarea
                      rows={3}
                      value={sessionData[field.name] ?? ''}
                      onChange={(e) => handleFieldChange(field.name, e.target.value)}
                      placeholder={field.placeholder || ''}
                      className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2.5 text-sm focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#7B6BA8]/40 focus:border-[#65558F]"
                    />
                  ) : field.type === 'select' ? (
                    <select
                      value={sessionData[field.name] ?? ''}
                      onChange={(e) => handleFieldChange(field.name, e.target.value)}
                      className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2.5 text-sm focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#7B6BA8]/40 focus:border-[#65558F]"
                    >
                      {(field.options || []).map((opt) => (
                        <option key={opt} value={opt}>
                          {opt}
                        </option>
                      ))}
                    </select>
                  ) : (
                    <input
                      type={field.type || 'text'}
                      value={sessionData[field.name] ?? ''}
                      onChange={(e) => handleFieldChange(field.name, e.target.value)}
                      placeholder={field.placeholder || ''}
                      className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3.5 py-2.5 text-sm focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#7B6BA8]/40 focus:border-[#65558F]"
                    />
                  )}
                </div>
              ))}
            </div>
          </Card>

          {/* Optional Session Feedback */}
          <Card>
            <h3 className="text-base font-semibold text-[#222629] mb-3">
              Post-Exercise Reflection (Optional)
            </h3>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div>
                <label className="block text-xs font-medium text-[#5A626A] mb-1">
                  Helpfulness (1–5)
                </label>
                <select
                  value={feedback.helpfulness_rating}
                  onChange={(e) =>
                    setFeedback((p) => ({ ...p, helpfulness_rating: Number(e.target.value) }))
                  }
                  className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3 py-2 text-sm"
                >
                  {[1, 2, 3, 4, 5].map((n) => (
                    <option key={n} value={n}>
                      {n} / 5
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-[#5A626A] mb-1">
                  Mood Before (1–10)
                </label>
                <input
                  type="number"
                  min={1}
                  max={10}
                  value={feedback.mood_before}
                  onChange={(e) => setFeedback((p) => ({ ...p, mood_before: e.target.value }))}
                  placeholder="Optional"
                  className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-[#5A626A] mb-1">
                  Mood After (1–10)
                </label>
                <input
                  type="number"
                  min={1}
                  max={10}
                  value={feedback.mood_after}
                  onChange={(e) => setFeedback((p) => ({ ...p, mood_after: e.target.value }))}
                  placeholder="Optional"
                  className="w-full rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] px-3 py-2 text-sm"
                />
              </div>
            </div>

            <div className="mt-5 flex flex-wrap justify-end gap-3">
              <Button
                variant="outline"
                disabled={saving}
                onClick={() => handleSave('in_progress')}
              >
                <Save className="h-4 w-4" />
                <span>Save Draft</span>
              </Button>
              <Button
                variant="sage"
                disabled={saving}
                onClick={() => handleSave('completed')}
              >
                <CheckCircle2 className="h-4 w-4" />
                <span>{saving ? 'Saving...' : 'Complete Exercise'}</span>
              </Button>
            </div>
          </Card>
        </div>
      )}
    </AppShell>
  );
}
