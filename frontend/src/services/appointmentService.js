import api from './api';

export const appointmentService = {
  // User / Patient discovery & booking
  listTherapists: async ({ search = '', specialization = '' } = {}) => {
    const params = {};
    if (search.trim()) params.search = search.trim();
    if (specialization.trim()) params.specialization = specialization.trim();
    const { data } = await api.get('/appointments/therapists', { params });
    return data;
  },

  getTherapistSlots: async (therapistId, dateStr = '') => {
    const params = {};
    if (dateStr) params.date = dateStr;
    const { data } = await api.get(`/appointments/therapists/${therapistId}/slots`, { params });
    return data;
  },

  bookAppointment: async ({ slot_id, reason = '' }) => {
    const { data } = await api.post('/appointments', {
      slot_id,
      reason: reason.trim() || null,
    });
    return data;
  },

  getMyAppointments: async () => {
    const { data } = await api.get('/appointments/my');
    return data;
  },

  cancelAppointment: async (appointmentId, cancellationReason = '') => {
    const { data } = await api.post(`/appointments/${appointmentId}/cancel`, {
      cancellation_reason: cancellationReason.trim() || null,
    });
    return data;
  },

  rescheduleAppointment: async (appointmentId, { new_slot_id, reason = null }) => {
    const payload = { new_slot_id };
    if (reason !== null && reason !== undefined) {
      payload.reason = reason.trim() || null;
    }
    const { data } = await api.post(`/appointments/${appointmentId}/reschedule`, payload);
    return data;
  },

  // Therapist slot & appointment management
  getTherapistSlotsManage: async ({ date = '', status = '' } = {}) => {
    const params = {};
    if (date) params.date = date;
    if (status) params.status = status;
    const { data } = await api.get('/appointments/therapist/slots', { params });
    return data;
  },

  createSlot: async (payload) => {
    const { data } = await api.post('/appointments/therapist/slots', payload);
    return data;
  },

  createSlotsBatch: async (payload) => {
    const { data } = await api.post('/appointments/therapist/slots/batch', payload);
    return data;
  },

  updateSlot: async (slotId, payload) => {
    const { data } = await api.patch(`/appointments/therapist/slots/${slotId}`, payload);
    return data;
  },

  deleteSlot: async (slotId) => {
    const { data } = await api.delete(`/appointments/therapist/slots/${slotId}`);
    return data;
  },

  getTherapistAppointments: async () => {
    const { data } = await api.get('/appointments/therapist/appointments');
    return data;
  },

  updateTherapistAppointmentStatus: async (appointmentId, { action, reason = '', block_slot = false }) => {
    const { data } = await api.post(`/appointments/therapist/appointments/${appointmentId}/status`, {
      action,
      reason: reason.trim() || null,
      block_slot,
    });
    return data;
  },
};
