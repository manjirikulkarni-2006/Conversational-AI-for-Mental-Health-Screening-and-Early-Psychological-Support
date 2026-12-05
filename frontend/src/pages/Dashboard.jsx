import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  ArrowRight,
  Calendar,
  ClipboardCheck,
  FileText,
  Headphones,
  MessageCircleHeart,
  PlaySquare,
  Smile,
  Sparkles,
  Stethoscope,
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
import { AppShell } from '../components/layout/AppShell';
import { Badge, Button, Card, EmptyState, LoadingSpinner } from '../components/common/UI';
import { progressService } from '../services/progressService';
import { getErrorMessage } from '../services/api';

export default function Dashboard() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadDashboard = async () => {
    setLoading(true);
    setError('');
    try {
      const res = await progressService.dashboard();
      setData(res);
    } catch (err) {
      setError(getErrorMessage(err, 'Failed to load dashboard data.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDashboard();
  }, []);

  const firstName = data?.user?.full_name?.split(' ')[0] || 'there';

  return (
    <AppShell
      title="Dashboard"
      description="Your personal well-being snapshot powered by your real records."
      headerActions={
        <Link to="/chat">
          <Button size="sm">
            <MessageCircleHeart className="h-4 w-4" />
            <span>Open AI Chat</span>
          </Button>
        </Link>
      }
    >
      {loading ? (
        <LoadingSpinner label="Loading your personal overview..." />
      ) : error ? (
        <Card className="border-rose-200 bg-rose-50/70">
          <p className="text-sm text-rose-800 mb-3">{error}</p>
          <Button variant="outline" size="sm" onClick={loadDashboard}>
            Retry
          </Button>
        </Card>
      ) : (
        <div className="space-y-6">
          {/* Welcome Card */}
          <Card className="bg-gradient-to-r from-[#F5F3FC] via-white to-[#F0F5F2] border-[#D7CCE9]">
            <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
              <div className="space-y-1.5">
                <Badge tone="lavender">Personal Well-Being Space</Badge>
                <h2 className="text-2xl font-bold text-[#222629]">
                  Hello, {firstName}. How are you feeling today?
                </h2>
                <p className="text-sm text-[#5A626A] max-w-2xl">
                  Start an empathetic conversation, log today&apos;s mood, take a quick PHQ-9 or
                  GAD-7 check-in, or practice a guided CBT skill at your own pace.
                </p>
              </div>
              <div className="flex flex-wrap gap-2.5 shrink-0">
                <Link to="/chat">
                  <Button>
                    <MessageCircleHeart className="h-4 w-4" />
                    <span>Talk to MindCare AI</span>
                  </Button>
                </Link>
                <Link to="/progress?logMood=1">
                  <Button variant="sage">
                    <Smile className="h-4 w-4" />
                    <span>Log Mood</span>
                  </Button>
                </Link>
              </div>
            </div>
          </Card>

          {/* Summary Cards Grid */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
            {/* Mood Summary */}
            <Card>
              <div className="flex items-center justify-between mb-3">
                <span className="text-xs font-semibold uppercase tracking-wider text-[#5A626A]">
                  Mood Overview
                </span>
                <div className="h-8 w-8 rounded-xl bg-[#F0F5F2] text-[#446554] flex items-center justify-center">
                  <Smile className="h-4 w-4" />
                </div>
              </div>
              {data.mood_overview.latest_mood ? (
                <div className="space-y-2">
                  <div className="flex items-baseline gap-2">
                    <span className="text-2xl font-bold text-[#222629]">
                      {data.mood_overview.latest_mood.mood_label}
                    </span>
                    <span className="text-sm font-medium text-[#446554]">
                      ({data.mood_overview.latest_mood.mood_score}/10)
                    </span>
                  </div>
                  <p className="text-xs text-[#5A626A]">
                    Total check-ins recorded: {data.mood_overview.total_entries}
                    {data.mood_overview.average_recent !== null &&
                      ` • Recent avg: ${data.mood_overview.average_recent}/10`}
                  </p>
                  <Link
                    to="/progress"
                    className="inline-flex items-center gap-1 text-xs font-semibold text-[#446554] hover:underline pt-1"
                  >
                    <span>View mood history</span>
                    <ArrowRight className="h-3.5 w-3.5" />
                  </Link>
                </div>
              ) : (
                <div className="space-y-3">
                  <p className="text-sm text-[#5A626A]">No mood check-ins recorded yet.</p>
                  <Link to="/progress?logMood=1">
                    <Button variant="outline" size="sm">
                      Log First Mood
                    </Button>
                  </Link>
                </div>
              )}
            </Card>

            {/* Assessments Summary */}
            <Card>
              <div className="flex items-center justify-between mb-3">
                <span className="text-xs font-semibold uppercase tracking-wider text-[#5A626A]">
                  Screening Results
                </span>
                <div className="h-8 w-8 rounded-xl bg-[#F5F3FC] text-[#65558F] flex items-center justify-center">
                  <ClipboardCheck className="h-4 w-4" />
                </div>
              </div>
              {data.assessment_overview.latest_phq9 || data.assessment_overview.latest_gad7 ? (
                <div className="space-y-2 text-sm">
                  <div className="flex items-center justify-between py-1 border-b border-[#F6F3EC]">
                    <span className="text-[#5A626A]">Latest PHQ-9</span>
                    {data.assessment_overview.latest_phq9 ? (
                      <Badge tone="lavender">
                        {data.assessment_overview.latest_phq9.total_score}/27 ·{' '}
                        {data.assessment_overview.latest_phq9.severity_level}
                      </Badge>
                    ) : (
                      <span className="text-xs text-[#5A626A]">Not completed</span>
                    )}
                  </div>
                  <div className="flex items-center justify-between py-1">
                    <span className="text-[#5A626A]">Latest GAD-7</span>
                    {data.assessment_overview.latest_gad7 ? (
                      <Badge tone="sage">
                        {data.assessment_overview.latest_gad7.total_score}/21 ·{' '}
                        {data.assessment_overview.latest_gad7.severity_level}
                      </Badge>
                    ) : (
                      <span className="text-xs text-[#5A626A]">Not completed</span>
                    )}
                  </div>
                  <Link
                    to="/assessments"
                    className="inline-flex items-center gap-1 text-xs font-semibold text-[#65558F] hover:underline pt-1"
                  >
                    <span>Open screenings</span>
                    <ArrowRight className="h-3.5 w-3.5" />
                  </Link>
                </div>
              ) : (
                <div className="space-y-3">
                  <p className="text-sm text-[#5A626A]">
                    No PHQ-9 or GAD-7 screenings completed yet.
                  </p>
                  <Link to="/assessments">
                    <Button variant="outline" size="sm">
                      Take a Screening
                    </Button>
                  </Link>
                </div>
              )}
            </Card>

            {/* Exercises Summary */}
            <Card>
              <div className="flex items-center justify-between mb-3">
                <span className="text-xs font-semibold uppercase tracking-wider text-[#5A626A]">
                  CBT Exercises & Plans
                </span>
                <div className="h-8 w-8 rounded-xl bg-[#F6F3EC] text-[#65558F] flex items-center justify-center">
                  <Sparkles className="h-4 w-4" />
                </div>
              </div>
              {data.exercise_overview.completed_count > 0 ||
              data.exercise_overview.recent_exercises.length > 0 ||
              data.exercise_overview.pending_activities_count > 0 ? (
                <div className="space-y-2">
                  <p className="text-2xl font-bold text-[#222629]">
                    {data.exercise_overview.completed_count}{' '}
                    <span className="text-sm font-normal text-[#5A626A]">completed</span>
                  </p>
                  <p className="text-xs text-[#5A626A]">
                    Pending planned activities: {data.exercise_overview.pending_activities_count}
                  </p>
                  <Link
                    to="/exercises"
                    className="inline-flex items-center gap-1 text-xs font-semibold text-[#65558F] hover:underline pt-1"
                  >
                    <span>Explore CBT exercises</span>
                    <ArrowRight className="h-3.5 w-3.5" />
                  </Link>
                </div>
              ) : (
                <div className="space-y-3">
                  <p className="text-sm text-[#5A626A]">
                    No CBT or relaxation exercises started yet.
                  </p>
                  <Link to="/exercises">
                    <Button variant="outline" size="sm">
                      Browse Exercises
                    </Button>
                  </Link>
                </div>
              )}
            </Card>
          </div>

          {/* Quick Access to Well-Being & Care Tools */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {[
              {
                to: '/relaxation',
                title: 'Relaxation & Sleep',
                desc: 'Calming rain, ocean, piano, guided breathing & sleep timers.',
                icon: Headphones,
                tone: 'bg-[#F0F5F2] text-[#446554]',
              },
              {
                to: '/videos',
                title: 'Explore Videos',
                desc: 'Curated & contextual self-help and CBT educational videos.',
                icon: PlaySquare,
                tone: 'bg-[#F5F3FC] text-[#65558F]',
              },
              {
                to: '/therapist',
                title: 'My Therapist',
                desc: 'Discover verified therapists, connect, message, or call.',
                icon: Stethoscope,
                tone: 'bg-[#F0F5F2] text-[#446554]',
              },
              {
                to: '/reports',
                title: 'Prepare My Therapy Report',
                desc: 'Preview, customize, and export a PDF summary for therapy.',
                icon: FileText,
                tone: 'bg-[#F5F3FC] text-[#65558F]',
              },
            ].map((item) => {
              const Icon = item.icon;
              return (
                <Link key={item.to} to={item.to} className="block group">
                  <Card className="h-full hover:border-[#65558F]/50 transition-colors" padding="p-4">
                    <div className="flex items-start gap-3">
                      <div className={`h-9 w-9 rounded-xl flex items-center justify-center shrink-0 ${item.tone}`}>
                        <Icon className="h-4.5 w-4.5" />
                      </div>
                      <div className="min-w-0">
                        <p className="text-sm font-semibold text-[#222629] group-hover:text-[#65558F] transition-colors">
                          {item.title}
                        </p>
                        <p className="text-xs text-[#5A626A] mt-0.5 leading-snug">{item.desc}</p>
                      </div>
                    </div>
                  </Card>
                </Link>
              );
            })}
          </div>

          {/* Chart & Recent Activity */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <Card className="lg:col-span-2">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h3 className="text-base font-semibold text-[#222629]">Mood Trend</h3>
                  <p className="text-xs text-[#5A626A]">
                    Based on your actual mood check-ins (scale 1–10)
                  </p>
                </div>
                <Link to="/progress" className="text-xs font-semibold text-[#65558F] hover:underline">
                  Full Progress →
                </Link>
              </div>
              {data.mood_overview.chart_data.length > 0 ? (
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={data.mood_overview.chart_data}>
                      <defs>
                        <linearGradient id="dashMoodFill" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="5%" stopColor="#7B6BA8" stopOpacity={0.35} />
                          <stop offset="95%" stopColor="#7B6BA8" stopOpacity={0.02} />
                        </linearGradient>
                      </defs>
                      <CartesianGrid strokeDasharray="3 3" stroke="#EFECE6" />
                      <XAxis dataKey="date" tick={{ fontSize: 12, fill: '#5A626A' }} />
                      <YAxis domain={[1, 10]} tick={{ fontSize: 12, fill: '#5A626A' }} />
                      <Tooltip
                        contentStyle={{
                          borderRadius: '12px',
                          border: '1px solid #E5E1D8',
                          fontSize: '12px',
                        }}
                      />
                      <Area
                        type="monotone"
                        dataKey="mood_score"
                        name="Mood Score"
                        stroke="#65558F"
                        strokeWidth={2.5}
                        fill="url(#dashMoodFill)"
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <EmptyState
                  icon={Activity}
                  title="No mood data to chart yet"
                  description="Log your mood check-ins over time to visualize genuine patterns here."
                  action={
                    <Link to="/progress?logMood=1">
                      <Button size="sm" variant="sage">
                        Log Your First Mood
                      </Button>
                    </Link>
                  }
                />
              )}
            </Card>

            <Card>
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-base font-semibold text-[#222629]">Recent Activity</h3>
                <Calendar className="h-4 w-4 text-[#5A626A]" />
              </div>
              {data.recent_activity.length > 0 ? (
                <div className="space-y-2.5">
                  {data.recent_activity.map((item, idx) => (
                    <Link
                      key={`${item.type}-${item.id}-${idx}`}
                      to={item.route}
                      className="block p-3 rounded-xl bg-[#FAF9F6] hover:bg-[#F5F3FC] border border-[#E5E1D8] transition-colors"
                    >
                      <p className="text-xs font-medium text-[#222629] line-clamp-1">
                        {item.title}
                      </p>
                      <p className="text-[11px] text-[#5A626A] mt-0.5">
                        {new Date(item.timestamp).toLocaleString()}
                      </p>
                    </Link>
                  ))}
                </div>
              ) : (
                <EmptyState
                  icon={MessageCircleHeart}
                  title="No activity yet"
                  description="Your recent conversations, screenings, mood check-ins, and exercises will appear here."
                  action={
                    <Link to="/chat">
                      <Button size="sm">Start Chatting</Button>
                    </Link>
                  }
                />
              )}
            </Card>
          </div>
        </div>
      )}
    </AppShell>
  );
}
