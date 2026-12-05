import api from './api';

export const reportService = {
  preview: async (dateFrom, dateTo) => {
    const { data } = await api.post('/reports/preview', {
      date_from: dateFrom,
      date_to: dateTo,
    });
    return data;
  },
  generate: async (payload) => {
    const { data } = await api.post('/reports/generate', payload);
    return data;
  },
  list: async () => {
    const { data } = await api.get('/reports');
    return data;
  },
  downloadPdf: async (reportId, filename = null) => {
    const response = await api.get(`/reports/${reportId}/download`, {
      responseType: 'blob',
    });
    const blob = new Blob([response.data], { type: 'application/pdf' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = filename || `MindCare_Therapy_Report_${reportId}.pdf`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  },
  share: async (reportId, payload) => {
    const { data } = await api.post(`/reports/${reportId}/share`, payload);
    return data;
  },
  revokeShare: async (reportId, shareId) => {
    const { data } = await api.post(`/reports/${reportId}/shares/${shareId}/revoke`);
    return data;
  },
  remove: async (reportId) => {
    const { data } = await api.delete(`/reports/${reportId}`);
    return data;
  },
};
