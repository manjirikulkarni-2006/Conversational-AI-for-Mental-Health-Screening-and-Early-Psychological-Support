import api from './api';

export const therapistService = {
  // Patient-side
  discover: async (params = {}) => {
    const { data } = await api.get('/therapists/discover', { params });
    return data;
  },
  myConnections: async () => {
    const { data } = await api.get('/therapists/my-connections');
    return data;
  },
  requestConnection: async (payload) => {
    const { data } = await api.post('/therapists/connections/request', payload);
    return data;
  },
  updatePermissions: async (connectionId, payload) => {
    const { data } = await api.put(`/therapists/connections/${connectionId}/permissions`, payload);
    return data;
  },

  // Shared messaging & appointments
  getMessages: async (connectionId) => {
    const { data } = await api.get(`/therapists/connections/${connectionId}/messages`);
    return data;
  },
  sendMessage: async (connectionId, content) => {
    const { data } = await api.post(`/therapists/connections/${connectionId}/messages`, { content });
    return data;
  },
  getConnectionAppointments: async (connectionId) => {
    const { data } = await api.get(`/therapists/connections/${connectionId}/appointments`);
    return data;
  },
  createAppointment: async (connectionId, payload) => {
    const { data } = await api.post(`/therapists/connections/${connectionId}/appointments`, payload);
    return data;
  },
  updateAppointment: async (appointmentId, payload) => {
    const { data } = await api.put(`/therapists/appointments/${appointmentId}`, payload);
    return data;
  },

  // Therapist Dashboard
  dashboardOverview: async () => {
    const { data } = await api.get('/therapists/dashboard/overview');
    return data;
  },
  getOwnProfile: async () => {
    const { data } = await api.get('/therapists/dashboard/profile');
    return data;
  },
  updateOwnProfile: async (payload) => {
    const { data } = await api.put('/therapists/dashboard/profile', payload);
    return data;
  },
  submitVerification: async (payload) => {
    const { data } = await api.post('/therapists/dashboard/profile/submit-verification', payload);
    return data;
  },
  getRequests: async () => {
    const { data } = await api.get('/therapists/dashboard/requests');
    return data;
  },
  respondToRequest: async (connectionId, action) => {
    const { data } = await api.post(`/therapists/dashboard/requests/${connectionId}/respond`, { action });
    return data;
  },
  getPatients: async () => {
    const { data } = await api.get('/therapists/dashboard/patients');
    return data;
  },
  getPatientDetails: async (patientId) => {
    const { data } = await api.get(`/therapists/dashboard/patients/${patientId}`);
    return data;
  },
  getSharedReports: async () => {
    const { data } = await api.get('/therapists/dashboard/shared-reports');
    return data;
  },
  getTherapistAppointments: async () => {
    const { data } = await api.get('/therapists/dashboard/appointments');
    return data;
  },
};
