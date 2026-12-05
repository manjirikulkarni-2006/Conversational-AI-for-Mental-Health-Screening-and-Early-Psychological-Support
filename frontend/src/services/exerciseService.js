import api from './api';

export const exerciseService = {
  listCatalog: async () => {
    const { data } = await api.get('/exercises');
    return data;
  },
  createSession: async (payload) => {
    const { data } = await api.post('/exercises/sessions', payload);
    return data;
  },
  updateSession: async (sessionId, payload) => {
    const { data } = await api.put(`/exercises/sessions/${sessionId}`, payload);
    return data;
  },
  history: async () => {
    const { data } = await api.get('/exercises/history');
    return data;
  },
  listPlans: async () => {
    const { data } = await api.get('/exercises/plans');
    return data;
  },
  updatePlan: async (planId, status) => {
    const { data } = await api.put(`/exercises/plans/${planId}`, { status });
    return data;
  },
};
