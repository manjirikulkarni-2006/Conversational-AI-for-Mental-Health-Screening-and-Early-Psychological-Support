import api from './api';

export const moodService = {
  logMood: async (payload) => {
    const { data } = await api.post('/mood', payload);
    return data;
  },
  history: async (days = null) => {
    const params = days ? { days } : {};
    const { data } = await api.get('/mood/history', { params });
    return data;
  },
};

export const progressService = {
  dashboard: async () => {
    const { data } = await api.get('/dashboard');
    return data;
  },
  overview: async (days = 30) => {
    const { data } = await api.get('/progress/overview', { params: { days } });
    return data;
  },
  weekly: async () => {
    const { data } = await api.get('/progress/weekly');
    return data;
  },
};

export const profileService = {
  getProfile: async () => {
    const { data } = await api.get('/users/profile');
    return data;
  },
  updateProfile: async (payload) => {
    const { data } = await api.put('/users/profile', payload);
    return data;
  },
  getPreferences: async () => {
    const { data } = await api.get('/users/preferences');
    return data;
  },
  updatePreferences: async (payload) => {
    const { data } = await api.put('/users/preferences', payload);
    return data;
  },
  getMemories: async () => {
    const { data } = await api.get('/memory');
    return data;
  },
  addMemory: async (payload) => {
    const { data } = await api.post('/memory', payload);
    return data;
  },
  updateMemoryPreferences: async (payload) => {
    const { data } = await api.put('/memory/preferences', payload);
    return data;
  },
  deleteMemory: async (memoryId) => {
    const { data } = await api.delete(`/memory/${memoryId}`);
    return data;
  },
  exportData: async () => {
    const { data } = await api.get('/users/export');
    return data;
  },
  deleteAccount: async () => {
    const { data } = await api.delete('/users/account');
    return data;
  },
};
