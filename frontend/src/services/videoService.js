import api from './api';

export const videoService = {
  categories: async () => {
    const { data } = await api.get('/videos/categories');
    return data;
  },
  list: async (params = {}) => {
    const { data } = await api.get('/videos', { params });
    return data;
  },
  toggleSave: async (videoId) => {
    const { data } = await api.post(`/videos/${videoId}/save`);
    return data;
  },
  markWatched: async (videoId) => {
    const { data } = await api.post(`/videos/${videoId}/watch`);
    return data;
  },
  setFeedback: async (videoId, feedback) => {
    const { data } = await api.post(`/videos/${videoId}/feedback`, { feedback });
    return data;
  },
};
