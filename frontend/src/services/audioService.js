import api from './api';

const API_BASE = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api').replace(/\/api\/?$/, '');

export const audioService = {
  categories: async () => {
    const { data } = await api.get('/audio/categories');
    return data;
  },
  listTracks: async (params = {}) => {
    const { data } = await api.get('/audio/tracks', { params });
    return data;
  },
  toggleFavorite: async (trackId) => {
    const { data } = await api.post(`/audio/tracks/${trackId}/favorite`);
    return data;
  },
  recordPlay: async (trackId, durationListenedSeconds = 0) => {
    const { data } = await api.post(`/audio/tracks/${trackId}/play`, {
      duration_listened_seconds: durationListenedSeconds,
    });
    return data;
  },
  getStreamUrl: (streamPath) => {
    if (!streamPath) return '';
    if (streamPath.startsWith('http')) return streamPath;
    return `${API_BASE}${streamPath}`;
  },
};
