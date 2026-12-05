import React, { useEffect, useRef, useState } from 'react';
import {
  Headphones,
  Heart,
  History,
  Moon,
  Pause,
  Play,
  Search,
  Timer,
  Volume2,
  VolumeX,
} from 'lucide-react';
import { AppShell } from '../components/layout/AppShell';
import { Badge, Button, Card, EmptyState, LoadingSpinner } from '../components/common/UI';
import { audioService } from '../services/audioService';
import { getErrorMessage } from '../services/api';
import { useToast } from '../context/ToastContext';

const SLEEP_TIMER_OPTIONS = [
  { label: 'Off', minutes: 0 },
  { label: '10 min', minutes: 10 },
  { label: '20 min', minutes: 20 },
  { label: '30 min', minutes: 30 },
  { label: '60 min', minutes: 60 },
];

const CATEGORY_LABELS = {
  rain_ocean_forest: 'Rain, Ocean & Forest',
  nature_white_noise: 'Nature & White Noise',
  relaxation_music_piano: 'Relaxation Music & Piano',
  guided_breathing_meditation: 'Guided Breathing & Sleep Meditation',
  mindfulness: 'Mindfulness Audio',
};

function formatTime(secs) {
  if (!Number.isFinite(secs) || secs < 0) return '0:00';
  const m = Math.floor(secs / 60);
  const s = Math.floor(secs % 60);
  return `${m}:${String(s).padStart(2, '0')}`;
}

export default function RelaxationSleep() {
  const [tracks, setTracks] = useState([]);
  const [categories, setCategories] = useState([]);
  const [selectedCategory, setSelectedCategory] = useState('all');
  const [viewTab, setViewTab] = useState('all'); // all | favorites | recent
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);

  const [currentTrack, setCurrentTrack] = useState(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(0);
  const [volume, setVolume] = useState(0.75);
  const [muted, setMuted] = useState(false);
  const [sleepMinutes, setSleepMinutes] = useState(0);
  const [sleepSecondsLeft, setSleepSecondsLeft] = useState(0);

  const audioRef = useRef(null);
  const { showToast } = useToast();

  const loadTracks = async () => {
    setLoading(true);
    try {
      const data = await audioService.listTracks({
        category: selectedCategory !== 'all' ? selectedCategory : undefined,
        search: search.trim() || undefined,
        favorites_only: viewTab === 'favorites',
        recent_only: viewTab === 'recent',
      });
      setTracks(data || []);
    } catch (err) {
      showToast(getErrorMessage(err, 'Failed to load relaxation audio tracks.'), 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    audioService.categories().then(setCategories).catch(() => {});
  }, []);

  useEffect(() => {
    loadTracks();
  }, [selectedCategory, viewTab]);

  // Sync volume & mute to audio element
  useEffect(() => {
    if (audioRef.current) {
      audioRef.current.volume = muted ? 0 : volume;
    }
  }, [volume, muted]);

  // Sleep timer countdown
  useEffect(() => {
    if (sleepSecondsLeft <= 0) return;
    const timerId = setInterval(() => {
      setSleepSecondsLeft((prev) => {
        if (prev <= 1) {
          clearInterval(timerId);
          if (audioRef.current) {
            audioRef.current.pause();
          }
          setIsPlaying(false);
          setSleepMinutes(0);
          showToast('Sleep timer finished. Audio playback paused gently.', 'info');
          return 0;
        }
        // Gentle fade during the final 10 seconds
        if (prev <= 10 && audioRef.current && !muted) {
          audioRef.current.volume = Math.max(0.05, volume * ((prev - 1) / 10));
        }
        return prev - 1;
      });
    }, 1000);
    return () => clearInterval(timerId);
  }, [sleepSecondsLeft > 0, volume, muted]);

  const handleSelectTrack = async (track) => {
    if (currentTrack?.id === track.id) {
      togglePlayPause();
      return;
    }
    setCurrentTrack(track);
    setCurrentTime(0);
    setDuration(track.duration_seconds || 0);
    if (audioRef.current) {
      audioRef.current.src = audioService.getStreamUrl(track.stream_url);
      audioRef.current.volume = muted ? 0 : volume;
      try {
        await audioRef.current.play();
        setIsPlaying(true);
      } catch {
        setIsPlaying(false);
      }
    }
    try {
      const updated = await audioService.recordPlay(track.id, 0);
      setTracks((prev) => prev.map((t) => (t.id === track.id ? updated : t)));
    } catch {
      // Non-blocking
    }
  };

  const togglePlayPause = async () => {
    if (!audioRef.current || !currentTrack) return;
    if (isPlaying) {
      audioRef.current.pause();
      setIsPlaying(false);
    } else {
      try {
        await audioRef.current.play();
        setIsPlaying(true);
      } catch {
        showToast('Click Play again to start audio playback.', 'info');
      }
    }
  };

  const handleSeek = (e) => {
    const next = Number(e.target.value);
    setCurrentTime(next);
    if (audioRef.current) {
      audioRef.current.currentTime = next;
    }
  };

  const handleSleepTimerSelect = (minutes) => {
    setSleepMinutes(minutes);
    setSleepSecondsLeft(minutes * 60);
    if (audioRef.current && !muted) {
      audioRef.current.volume = volume;
    }
    if (minutes > 0) {
      showToast(`Sleep timer set for ${minutes} minutes.`, 'success');
    } else {
      showToast('Sleep timer turned off.', 'info');
    }
  };

  const handleToggleFavorite = async (e, track) => {
    e.stopPropagation();
    try {
      const updated = await audioService.toggleFavorite(track.id);
      setTracks((prev) => {
        const next = prev.map((t) => (t.id === track.id ? updated : t));
        return viewTab === 'favorites' ? next.filter((t) => t.is_favorite) : next;
      });
      if (currentTrack?.id === track.id) {
        setCurrentTrack(updated);
      }
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not update favorites.'), 'error');
    }
  };

  return (
    <AppShell
      title="Relaxation & Sleep"
      description="Original ambient soundscapes, piano, guided breathing, and mindfulness audio with sleep timer."
    >
      <audio
        ref={audioRef}
        loop
        onTimeUpdate={() => {
          if (audioRef.current) setCurrentTime(audioRef.current.currentTime);
        }}
        onLoadedMetadata={() => {
          if (audioRef.current && Number.isFinite(audioRef.current.duration)) {
            setDuration(audioRef.current.duration);
          }
        }}
        onEnded={() => setIsPlaying(false)}
      />

      <div className="space-y-6">
        {/* Active Audio Player & Sleep Timer */}
        <Card className="bg-gradient-to-r from-[#F5F3FC] via-white to-[#F0F5F2] border-[#D7CCE9]">
          <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-5">
            <div className="flex items-center gap-4 min-w-0">
              <button
                type="button"
                onClick={togglePlayPause}
                disabled={!currentTrack}
                className="h-12 w-12 rounded-2xl bg-[#65558F] hover:bg-[#55477B] disabled:opacity-40 text-white flex items-center justify-center shrink-0 shadow-sm cursor-pointer"
                aria-label={isPlaying ? 'Pause' : 'Play'}
              >
                {isPlaying ? <Pause className="h-5 w-5" /> : <Play className="h-5 w-5 ml-0.5" />}
              </button>
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <Badge tone="lavender">
                    {currentTrack ? 'Now Playing (Loop)' : 'Select a Track'}
                  </Badge>
                  {sleepSecondsLeft > 0 && (
                    <Badge tone="sage">
                      <Moon className="h-3 w-3" />
                      <span>Sleep in {formatTime(sleepSecondsLeft)}</span>
                    </Badge>
                  )}
                </div>
                <h2 className="text-base font-semibold text-[#222629] truncate mt-1">
                  {currentTrack ? currentTrack.title : 'Choose any soundscape below to begin'}
                </h2>
                <p className="text-xs text-[#5A626A] truncate">
                  {currentTrack
                    ? `${CATEGORY_LABELS[currentTrack.category] || currentTrack.category} · ${currentTrack.license_type}`
                    : 'Supports seamless looping, volume control, and 10–60 minute sleep timers.'}
                </p>
              </div>
            </div>

            {/* Progress + Volume */}
            <div className="flex-1 max-w-md space-y-2">
              <div className="flex items-center gap-2.5">
                <span className="text-[11px] font-mono text-[#5A626A] w-9">
                  {formatTime(currentTime)}
                </span>
                <input
                  type="range"
                  min={0}
                  max={duration || 1}
                  step={0.1}
                  value={currentTime}
                  disabled={!currentTrack}
                  onChange={handleSeek}
                  className="flex-1 accent-[#65558F] cursor-pointer"
                  aria-label="Audio progress"
                />
                <span className="text-[11px] font-mono text-[#5A626A] w-9 text-right">
                  {formatTime(duration)}
                </span>
              </div>

              <div className="flex items-center justify-between gap-4">
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setMuted((m) => !m)}
                    className="p-1 text-[#5A626A] hover:text-[#222629] cursor-pointer"
                    aria-label={muted ? 'Unmute' : 'Mute'}
                  >
                    {muted || volume === 0 ? (
                      <VolumeX className="h-4 w-4" />
                    ) : (
                      <Volume2 className="h-4 w-4" />
                    )}
                  </button>
                  <input
                    type="range"
                    min={0}
                    max={1}
                    step={0.05}
                    value={muted ? 0 : volume}
                    onChange={(e) => {
                      setMuted(false);
                      setVolume(Number(e.target.value));
                    }}
                    className="w-24 accent-[#446554] cursor-pointer"
                    aria-label="Volume"
                  />
                </div>

                {/* Sleep Timer Buttons */}
                <div className="flex items-center gap-1 flex-wrap">
                  <Timer className="h-3.5 w-3.5 text-[#5A626A] mr-0.5" />
                  {SLEEP_TIMER_OPTIONS.map((opt) => (
                    <button
                      key={opt.minutes}
                      type="button"
                      onClick={() => handleSleepTimerSelect(opt.minutes)}
                      className={`px-2 py-1 rounded-lg text-[11px] font-medium border cursor-pointer transition-colors ${
                        sleepMinutes === opt.minutes
                          ? 'bg-[#446554] text-white border-[#446554]'
                          : 'bg-white text-[#5A626A] border-[#E5E1D8] hover:bg-[#FAF9F6]'
                      }`}
                    >
                      {opt.label}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </Card>

        {/* Search & Filters */}
        <Card padding="p-4">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                loadTracks();
              }}
              className="flex-1 flex gap-2"
            >
              <div className="relative flex-1">
                <Search className="h-4 w-4 text-[#5A626A] absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search rain, ocean, piano, white noise, breathing..."
                  className="w-full pl-10 pr-4 py-2 rounded-xl border border-[#E5E1D8] bg-[#FAF9F6] text-sm"
                />
              </div>
              <Button type="submit">Filter</Button>
            </form>

            <div className="flex items-center gap-1.5">
              {[
                { id: 'all', label: 'All Sounds', icon: Headphones },
                { id: 'favorites', label: 'Favorites', icon: Heart },
                { id: 'recent', label: 'Recently Played', icon: History },
              ].map((tab) => {
                const Icon = tab.icon;
                const active = viewTab === tab.id;
                return (
                  <button
                    key={tab.id}
                    type="button"
                    onClick={() => setViewTab(tab.id)}
                    className={`inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-medium border cursor-pointer transition-colors ${
                      active
                        ? 'bg-[#65558F] text-white border-[#65558F]'
                        : 'bg-white text-[#5A626A] border-[#E5E1D8] hover:bg-[#FAF9F6]'
                    }`}
                  >
                    <Icon className="h-3.5 w-3.5" />
                    <span>{tab.label}</span>
                  </button>
                );
              })}
            </div>
          </div>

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
              All Categories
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
        </Card>

        {/* Tracks Grid */}
        {loading ? (
          <LoadingSpinner label="Loading soundscapes..." />
        ) : tracks.length === 0 ? (
          <EmptyState
            icon={Headphones}
            title="No audio tracks found"
            description="Adjust your search or category filter to explore MindCare AI's audio library."
          />
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {tracks.map((track) => {
              const active = currentTrack?.id === track.id;
              return (
                <Card
                  key={track.id}
                  padding="p-4"
                  className={`transition-all ${
                    active ? 'border-[#65558F] bg-[#F5F3FC]/40' : 'hover:border-[#D7CCE9]'
                  }`}
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex items-start gap-3 min-w-0">
                      <button
                        type="button"
                        onClick={() => handleSelectTrack(track)}
                        className={`h-11 w-11 rounded-xl flex items-center justify-center shrink-0 cursor-pointer transition-colors ${
                          active && isPlaying
                            ? 'bg-[#65558F] text-white'
                            : 'bg-[#F0F5F2] text-[#446554] hover:bg-[#446554] hover:text-white'
                        }`}
                        aria-label={active && isPlaying ? `Pause ${track.title}` : `Play ${track.title}`}
                      >
                        {active && isPlaying ? (
                          <Pause className="h-4.5 w-4.5" />
                        ) : (
                          <Play className="h-4.5 w-4.5 ml-0.5" />
                        )}
                      </button>

                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <h3 className="text-sm font-semibold text-[#222629]">{track.title}</h3>
                          <Badge tone="neutral">{track.duration_label}</Badge>
                        </div>
                        <p className="text-[11px] font-medium text-[#65558F] mt-0.5">
                          {CATEGORY_LABELS[track.category] || track.category}
                        </p>
                        <p className="text-xs text-[#5A626A] mt-1 leading-relaxed">
                          {track.description}
                        </p>
                        {track.last_played_at && (
                          <p className="text-[11px] text-[#446554] mt-1.5">
                            Last played {new Date(track.last_played_at).toLocaleString()}
                          </p>
                        )}
                      </div>
                    </div>

                    <button
                      type="button"
                      onClick={(e) => handleToggleFavorite(e, track)}
                      className={`p-2 rounded-xl border cursor-pointer shrink-0 transition-colors ${
                        track.is_favorite
                          ? 'bg-rose-50 border-rose-200 text-rose-600'
                          : 'bg-white border-[#E5E1D8] text-[#5A626A] hover:text-rose-600'
                      }`}
                      aria-label={track.is_favorite ? 'Remove from favorites' : 'Add to favorites'}
                    >
                      <Heart
                        className={`h-4 w-4 ${track.is_favorite ? 'fill-rose-600' : ''}`}
                      />
                    </button>
                  </div>
                </Card>
              );
            })}
          </div>
        )}
      </div>
    </AppShell>
  );
}
