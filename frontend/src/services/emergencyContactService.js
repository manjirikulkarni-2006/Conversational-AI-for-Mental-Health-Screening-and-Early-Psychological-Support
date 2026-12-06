import api from './api';

export const emergencyContactService = {
  list: async () => {
    const { data } = await api.get('/emergency-contacts');
    return data;
  },
  create: async (payload) => {
    const { data } = await api.post('/emergency-contacts', payload);
    return data;
  },
  update: async (id, payload) => {
    const { data } = await api.put(`/emergency-contacts/${id}`, payload);
    return data;
  },
  remove: async (id) => {
    const { data } = await api.delete(`/emergency-contacts/${id}`);
    return data;
  },
};
