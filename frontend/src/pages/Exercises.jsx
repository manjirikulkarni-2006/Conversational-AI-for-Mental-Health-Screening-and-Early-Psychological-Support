import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  BookOpenCheck,
  Brain,
  CheckCircle2,
  Clock,
  Footprints,
  Sparkles,
  Wind,
} from 'lucide-react';
import { AppShell } from '../components/layout/AppShell';
import { Badge, Button, Card, EmptyState, LoadingSpinner } from '../components/common/UI';
import { exerciseService } from '../services/exerciseService';
import { getErrorMessage } from '../services/api';
import { useToast } from '../context/ToastContext';
import { formatDateTime } from '../utils/dateTime';
const CATEGORY_META = {
  thought_record: { label: 'Thought Record', icon: Brain, tone: 'lavender' },
  behavioral_activation: { label: 'Behavioral Activation', icon: Footprints, tone: 'sage' },
  breathing_relaxation: { label: 'Breathing & Relaxation', icon: Wind, tone: 'lavender' },
  mood_journaling: { label: 'Mood Journaling', icon: BookOpenCheck, tone: 'sage' },
};

export default function Exercises() {
  const [catalog, setCatalog] = useState([]);
  const [history, setHistory] = useState([]);
  const [selectedCategory, setSelectedCategory] = useState('all');
  const [loading, setLoading] = useState(true);
  const { showToast } = useToast();

  useEffect(() => {
    Promise.all([exerciseService.listCatalog(), exerciseService.history()])
      .then(([cat, hist]) => {
        setCatalog(cat);
        setHistory(hist);
      })
      .catch((err) => showToast(getErrorMessage(err, 'Could not load exercises.'), 'error'))
      .finally(() => setLoading(false));
  }, [showToast]);

  const filtered =
    selectedCategory === 'all'
      ? catalog
      : catalog.filter((item) => item.category === selectedCategory);

  return (
    <AppShell
      title="CBT & Self-Help Exercises"
      description="Evidence-informed exercises across four structured therapeutic categories."
    >
      {loading ? (
        <LoadingSpinner label="Loading exercise library..." />
      ) : (
        <div className="space-y-6">
          {/* Category Filter */}
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => setSelectedCategory('all')}
              className={`px-3.5 py-2 rounded-xl text-xs font-semibold border transition-colors cursor-pointer ${
                selectedCategory === 'all'
                  ? 'bg-[#65558F] text-white border-[#65558F]'
                  : 'bg-white text-[#5A626A] border-[#E5E1D8] hover:bg-[#FAF9F6]'
              }`}
            >
              All Categories
            </button>
            {Object.entries(CATEGORY_META).map(([key, meta]) => (
              <button
                key={key}
                type="button"
                onClick={() => setSelectedCategory(key)}
                className={`px-3.5 py-2 rounded-xl text-xs font-semibold border transition-colors cursor-pointer ${
                  selectedCategory === key
                    ? 'bg-[#65558F] text-white border-[#65558F]'
                    : 'bg-white text-[#5A626A] border-[#E5E1D8] hover:bg-[#FAF9F6]'
                }`}
              >
                {meta.label}
              </button>
            ))}
          </div>

          {/* Exercise Catalog Grid */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {filtered.map((item) => {
              const meta = CATEGORY_META[item.category] || {
                label: item.category,
                icon: Sparkles,
                tone: 'lavender',
              };
              const Icon = meta.icon;
              return (
                <Card key={item.id} className="flex flex-col justify-between">
                  <div className="space-y-3">
                    <div className="flex items-center justify-between gap-2">
                      <Badge tone={meta.tone}>
                        <Icon className="h-3.5 w-3.5" />
                        <span>{meta.label}</span>
                      </Badge>
                      <span className="text-xs text-[#5A626A] inline-flex items-center gap-1">
                        <Clock className="h-3.5 w-3.5" />
                        {item.estimated_minutes} min
                      </span>
                    </div>
                    <h2 className="text-lg font-bold text-[#222629]">{item.title}</h2>
                    <p className="text-sm text-[#5A626A] leading-relaxed">{item.description}</p>
                  </div>

                  <div className="mt-5 pt-4 border-t border-[#F6F3EC]">
                    <Link to={`/exercises/${item.id}`}>
                      <Button className="w-full sm:w-auto">
                        <span>Start Exercise</span>
                        <ArrowRight className="h-4 w-4" />
                      </Button>
                    </Link>
                  </div>
                </Card>
              );
            })}
          </div>

          {/* Past Sessions */}
          <Card>
            <h3 className="text-base font-semibold text-[#222629] mb-1">Completed &amp; Saved Sessions</h3>
            <p className="text-xs text-[#5A626A] mb-4">
              Review your previous CBT reflections, breathing runs, and behavioral plans.
            </p>

            {history.length === 0 ? (
              <EmptyState
                icon={Sparkles}
                title="No exercise sessions saved yet"
                description="Start any exercise above to record your reflections and track your practice."
              />
            ) : (
              <div className="space-y-3">
                {history.map((session) => (
                  <div
                    key={session.id}
                    className="p-4 rounded-xl bg-[#FAF9F6] border border-[#E5E1D8] flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                  >
                    <div className="space-y-1">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span className="text-sm font-semibold text-[#222629]">{session.title}</span>
                        <Badge tone={session.status === 'completed' ? 'sage' : 'amber'}>
                          {session.status === 'completed' && <CheckCircle2 className="h-3 w-3" />}
                          {session.status.replace('_', ' ')}
                        </Badge>
                        {session.duration_seconds !== null && session.duration_seconds !== undefined && (
                          <span className="text-xs text-[#5A626A]">
                            {Math.max(1, Math.round(session.duration_seconds / 60))} min
                          </span>
                        )}
                      </div>
                      <p className="text-xs text-[#5A626A]">
                        {formatDateTime(session.started_at)}
                      </p>
                      {session.session_data && Object.keys(session.session_data).length > 0 && (
                        <div className="mt-2 text-xs text-[#4C535A] space-y-1">
                          {Object.entries(session.session_data)
                            .filter(([, val]) => val !== '' && val !== null && val !== undefined)
                            .slice(0, 3)
                            .map(([k, v]) => (
                              <p key={k} className="line-clamp-1">
                                <span className="font-medium capitalize">
                                  {k.replace(/_/g, ' ')}:
                                </span>{' '}
                                {String(v)}
                              </p>
                            ))}
                        </div>
                      )}
                    </div>

                    <Link to={`/exercises/${session.exercise_id}?session=${session.id}`}>
                      <Button variant="outline" size="sm">
                        Review / Edit
                      </Button>
                    </Link>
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
