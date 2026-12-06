import api from './api';

export const therapistService = {
  // User / Patient endpoints
  listDirectory: async () => {
    const { data } = await api.get('/therapists');
    return data;
  },
  getMyConnections: async () => {
    const { data } = await api.get('/therapists/connections/my');
    return data;
  },
  requestConnection: async (therapist_id, request_note = '', share_full_report = false) => {
    const { data } = await api.post('/therapists/connections/request', {
      therapist_id,
      request_note: request_note || null,
      share_full_report: Boolean(share_full_report),
    });
    return data;
  },
  updateSharingConsent: async (connectionId, payload) => {
    const { data } = await api.put(`/therapists/connections/${connectionId}/consent`, payload);
    return data;
  },

  // Therapist portal endpoints
  getDashboard: async () => {
    const { data } = await api.get('/therapists/me/dashboard');
    return data;
  },
  getOwnProfile: async () => {
    const { data } = await api.get('/therapists/me/profile');
    return data;
  },
  updateOwnProfile: async (payload) => {
    const { data } = await api.put('/therapists/me/profile', payload);
    return data;
  },
  respondToRequest: async (connectionId, action, response_note = '') => {
    const { data } = await api.post(`/therapists/connections/${connectionId}/respond`, {
      action,
      response_note: response_note || null,
    });
    return data;
  },
  getPatients: async () => {
    const { data } = await api.get('/therapists/me/patients');
    return data;
  },
  getPatientDetails: async (connectionId) => {
    const { data } = await api.get(`/therapists/me/patients/${connectionId}`);
    return data;
  },

  // Shared 1-on-1 secure messaging endpoints
  getUnreadCount: async () => {
    const { data } = await api.get('/therapists/messages/unread-count');
    return data;
  },
  getMessages: async (connectionId) => {
    const { data } = await api.get(`/therapists/connections/${connectionId}/messages`);
    return data;
  },
  sendMessage: async (connectionId, content) => {
    const { data } = await api.post(`/therapists/connections/${connectionId}/messages`, {
      content,
    });
    return data;
  },
};
