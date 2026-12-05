import React, { useEffect, useState } from 'react';
import {
  Bookmark,
  BookmarkCheck,
  Clock,
  ExternalLink,
  History,
  Play,
  PlaySquare,
  Search,
  ThumbsDown,
  ThumbsUp,
  X,
} from 'lucide-react';
import { AppShell } from '../components/layout/AppShell';
import { Badge, Button, Card, EmptyState, LoadingSpinner } from '../components/common/UI';
import { videoService } from '../services/videoService';
import { getErrorMessage } from '../services/api';
import { useToast } from '../context/ToastContext';

const CATEGORY_LABELS = {
  academic_stress: 'Academic Stress & Anxiety',
  cbt: 'CBT & Cognitive Restructuring',
  breathing_relaxation: 'Breathing & Relaxation',
  mindfulness_grounding: 'Mindfulness & Grounding',
  sleep_hygiene: 'Sleep Hygiene',
  emotional_regulation: 'Emotional Regulation',
};

export default function ExploreVideos() {
  const [videos, setVideos] = useState([]);
  const [categories, setCategories] = useState([]);
  const [selectedCategory, setSelectedCategory] = useState('all');
  const [viewTab, setViewTab] = useState('all'); // all | saved | watched
  const [search, setSearch] = useState('');
  const [apiNotice, setApiNotice] = useState('');
  const [apiConfigured, setApiConfigured] = useState(false);
  const [loading, setLoading] = useState(true);
  const [activeVideo, setActiveVideo] = useState(null);

  const { showToast } = useToast();

  const loadVideos = async (overrides = {}) => {
    setLoading(true);
    try {
      const cat = overrides.category ?? selectedCategory;
      const q = overrides.search ?? search;
      const tab = overrides.viewTab ?? viewTab;
      const useApi = overrides.useYoutubeApi ?? false;

      const data = await videoService.list({
        category: cat !== 'all' ? cat : undefined,
        search: q.trim() || undefined,
        saved_only: tab === 'saved',
        watched_only: tab === 'watched',
        use_youtube_api: useApi,
      });
      setVideos(data.videos || []);
      setApiConfigured(Boolean(data.youtube_api_configured));
      setApiNotice(data.api_notice || '');
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not load videos.'), 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    videoService.categories().then(setCategories).catch(() => {});
  }, []);

  useEffect(() => {
    loadVideos();
  }, [selectedCategory, viewTab]);

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    loadVideos({ useYoutubeApi: apiConfigured && Boolean(search.trim()) });
  };

  const handleWatch = async (video) => {
    setActiveVideo(video);
    try {
      const updated = await videoService.markWatched(video.id);
      setVideos((prev) => prev.map((v) => (v.id === video.id ? updated : v)));
    } catch {
      // Non-blocking
    }
  };

  const handleToggleSave = async (video) => {
    try {
      const updated = await videoService.toggleSave(video.id);
      setVideos((prev) => {
        const next = prev.map((v) => (v.id === video.id ? updated : v));
        return viewTab === 'saved' ? next.filter((v) => v.is_saved) : next;
      });
      showToast(updated.is_saved ? 'Video saved to your library.' : 'Removed from saved videos.', 'success');
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not update saved state.'), 'error');
    }
  };

  const handleFeedback = async (video, nextValue) => {
    const feedback = video.feedback === nextValue ? null : nextValue;
    try {
      const updated = await videoService.setFeedback(video.id, feedback);
      setVideos((prev) => prev.map((v) => (v.id === video.id ? updated : v)));
      if (feedback) {
        showToast(
          feedback === 'helpful'
            ? 'Marked helpful. Future chat suggestions will prioritize similar topics.'
            : 'Marked not helpful. We will avoid suggesting this video in chat.',
          'info'
        );
      }
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not save feedback.'), 'error');
    }
  };

  return (
    <AppShell
      title="Explore Videos"
      description="Evidence-informed psychoeducational, CBT, breathing, mindfulness, and sleep videos."
    >
      <div className="space-y-5">
        {/* Search & View Filters */}
        <Card padding="p-4">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
            <form onSubmit={handleSearchSubmit} className="flex-1 flex gap-2">
              <div className="relative flex-1">
                <Search className="h-4 w-4 text-[#5A626A] absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search topics (e.g., exam stress, box breathing, CBT, sleep)..."
                  className="w-full pl-10 pr-4 py-2 rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] text-sm"
                />
              </div>
              <Button type="submit" size="md">
                Search
              </Button>
            </form>

            <div className="flex items-center gap-1.5">
              {[
                { id: 'all', label: 'All Videos', icon: PlaySquare },
                { id: 'saved', label: 'Saved', icon: Bookmark },
                { id: 'watched', label: 'Watched', icon: History },
              ].map((t) => {
                const Icon = t.icon;
                const active = viewTab === t.id;
                return (
                  <button
                    key={t.id}
                    type="button"
                    onClick={() => setViewTab(t.id)}
                    className={`inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-medium border cursor-pointer transition-colors ${
                      active
                        ? 'bg-[#65558F] text-white border-[#65558F]'
                        : 'bg-white text-[#5A626A] border-[#E5E1D8] hover:bg-[#FAF9F6]'
                    }`}
                  >
                    <Icon className="h-3.5 w-3.5" />
                    <span>{t.label}</span>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Category Filter Chips */}
          <div className="flex flex-wrap gap-2 mt-3 pt-3 border-t border-[#E5E1D8]">
            <button
              type="button"
              onClick={() => setSelectedCategory('all')}
              className={`px-3 py-1 rounded-full text-xs font-medium border cursor-pointer transition-colors ${
                selectedCategory === 'all'
                  ? 'bg-[#446554] text-white border-[#446554]'
                  : 'bg-[#FAF9F6] text-[#5A626A] border-[#E5E1D8] hover:bg-white'
              }`}
            >
              All Topics
            </button>
            {categories.map((cat) => (
              <button
                key={cat.id}
                type="button"
                onClick={() => setSelectedCategory(cat.id)}
                className={`px-3 py-1 rounded-full text-xs font-medium border cursor-pointer transition-colors ${
                  selectedCategory === cat.id
                    ? 'bg-[#446554] text-white border-[#446554]'
                    : 'bg-[#FAF9F6] text-[#5A626A] border-[#E5E1D8] hover:bg-white'
                }`}
              >
                {cat.label}
              </button>
            ))}
          </div>

          {apiNotice && (
            <p className="mt-2.5 text-[11px] text-[#5A626A]">{apiNotice}</p>
          )}
        </Card>

        {/* Videos Grid */}
        {loading ? (
          <LoadingSpinner label="Loading self-help videos..." />
        ) : videos.length === 0 ? (
          <EmptyState
            icon={PlaySquare}
            title="No videos match this filter"
            description="Try clearing your search query or switching to All Videos."
            action={
              <Button
                size="sm"
                variant="outline"
                onClick={() => {
                  setSearch('');
                  setSelectedCategory('all');
                  setViewTab('all');
                  loadVideos({ search: '', category: 'all', viewTab: 'all' });
                }}
              >
                Reset Filters
              </Button>
            }
          />
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
            {videos.map((v) => (
              <Card key={v.id} padding="p-0" className="overflow-hidden flex flex-col">
                <div
                  onClick={() => handleWatch(v)}
                  className="relative aspect-video bg-[#EAE4F7] cursor-pointer group"
                >
                  <img
                    src={v.thumbnail_url}
                    alt={v.title}
                    className="w-full h-full object-cover group-hover:scale-[1.02] transition-transform duration-200"
                    loading="lazy"
                  />
                  <div className="absolute inset-0 bg-black/20 opacity-0 group-hover:opacity-100 transition-opacity flex items-center justify-center">
                    <div className="h-12 w-12 rounded-full bg-white/95 text-[#65558F] flex items-center justify-center shadow-md">
                      <Play className="h-5 w-5 ml-0.5" />
                    </div>
                  </div>
                  {v.duration_label && (
                    <span className="absolute bottom-2 right-2 px-2 py-0.5 rounded-md bg-black/75 text-white text-xs font-semibold inline-flex items-center gap-1">
                      <Clock className="h-3 w-3" />
                      {v.duration_label}
                    </span>
                  )}
                </div>

                <div className="p-4 flex-1 flex flex-col justify-between gap-3">
                  <div>
                    <div className="flex items-center justify-between gap-2 mb-1.5">
                      <Badge tone="lavender">
                        {CATEGORY_LABELS[v.category] || v.category.replace(/_/g, ' ')}
                      </Badge>
                      {v.watch_count > 0 && (
                        <span className="text-[11px] text-[#446554] font-medium">
                          Watched ({v.watch_count}×)
                        </span>
                      )}
                    </div>
                    <h3 className="text-sm font-semibold text-[#222629] line-clamp-2">{v.title}</h3>
                    <p className="text-xs text-[#5A626A] mt-0.5">{v.channel_name}</p>
                    {v.description && (
                      <p className="text-xs text-[#4C535A] mt-2 line-clamp-2 leading-relaxed">
                        {v.description}
                      </p>
                    )}
                  </div>

                  <div className="pt-3 border-t border-[#E5E1D8] flex items-center justify-between gap-2">
                    <div className="flex items-center gap-1.5">
                      <Button size="sm" onClick={() => handleWatch(v)}>
                        <Play className="h-3.5 w-3.5" />
                        <span>Play</span>
                      </Button>
                      <a
                        href={v.watch_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="p-2 rounded-xl border border-[#E5E1D8] text-[#5A626A] hover:text-[#65558F] hover:bg-[#FAF9F6]"
                        title="Open on YouTube"
                      >
                        <ExternalLink className="h-3.5 w-3.5" />
                      </a>
                    </div>

                    <div className="flex items-center gap-1">
                      <button
                        type="button"
                        onClick={() => handleFeedback(v, 'helpful')}
                        className={`p-1.5 rounded-lg border cursor-pointer transition-colors ${
                          v.feedback === 'helpful'
                            ? 'bg-[#F0F5F2] border-[#446554] text-[#446554]'
                            : 'border-transparent text-[#5A626A] hover:bg-[#FAF9F6]'
                        }`}
                        title="Helpful"
                        aria-label="Mark helpful"
                      >
                        <ThumbsUp className="h-3.5 w-3.5" />
                      </button>
                      <button
                        type="button"
                        onClick={() => handleFeedback(v, 'not_helpful')}
                        className={`p-1.5 rounded-lg border cursor-pointer transition-colors ${
                          v.feedback === 'not_helpful'
                            ? 'bg-rose-50 border-rose-300 text-rose-700'
                            : 'border-transparent text-[#5A626A] hover:bg-[#FAF9F6]'
                        }`}
                        title="Not helpful"
                        aria-label="Mark not helpful"
                      >
                        <ThumbsDown className="h-3.5 w-3.5" />
                      </button>
                      <button
                        type="button"
                        onClick={() => handleToggleSave(v)}
                        className={`p-1.5 rounded-lg border cursor-pointer transition-colors ${
                          v.is_saved
                            ? 'bg-[#F5F3FC] border-[#65558F] text-[#65558F]'
                            : 'border-transparent text-[#5A626A] hover:bg-[#FAF9F6]'
                        }`}
                        title={v.is_saved ? 'Saved' : 'Save video'}
                        aria-label="Save video"
                      >
                        {v.is_saved ? (
                          <BookmarkCheck className="h-3.5 w-3.5" />
                        ) : (
                          <Bookmark className="h-3.5 w-3.5" />
                        )}
                      </button>
                    </div>
                  </div>
                </div>
              </Card>
            ))}
          </div>
        )}
      </div>

      {/* Inline Video Player Modal */}
      {activeVideo && (
        <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-[1px] flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-3xl w-full overflow-hidden border border-[#E5E1D8] shadow-xl">
            <div className="flex items-center justify-between px-4 py-3 border-b border-[#E5E1D8]">
              <div className="min-w-0 pr-3">
                <h3 className="text-sm font-semibold text-[#222629] truncate">{activeVideo.title}</h3>
                <p className="text-xs text-[#5A626A]">{activeVideo.channel_name}</p>
              </div>
              <button
                type="button"
                onClick={() => setActiveVideo(null)}
                className="p-1.5 rounded-lg text-[#5A626A] hover:bg-[#FAF9F6] cursor-pointer"
                aria-label="Close video player"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="aspect-video bg-black">
              <iframe
                src={`${activeVideo.embed_url}?autoplay=1`}
                title={activeVideo.title}
                className="w-full h-full"
                allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                allowFullScreen
              />
            </div>
            <div className="px-4 py-3 flex items-center justify-between bg-[#FAF9F6] text-xs gap-3">
              <p className="text-[#5A626A] line-clamp-2">{activeVideo.description}</p>
              <a
                href={activeVideo.watch_url}
                target="_blank"
                rel="noopener noreferrer"
                className="font-semibold text-[#65558F] hover:underline shrink-0"
              >
                Open on YouTube ↗
              </a>
            </div>
          </div>
        </div>
      )}
    </AppShell>
  );
}
