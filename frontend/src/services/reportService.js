import api from './api';

function extractFilename(headers, fallback = 'mindcare-mental-health-report.pdf') {
  const disposition = headers?.['content-disposition'] || headers?.['Content-Disposition'];
  if (!disposition) return fallback;
  const match = /filename="?([^";]+)"?/i.exec(disposition);
  return match && match[1] ? match[1] : fallback;
}

function triggerBlobDownload(blobData, filename) {
  const blob = new Blob([blobData], { type: 'application/pdf' });
  const url = window.URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.setAttribute('download', filename);
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(url);
}

export const reportService = {
  // Patient / User endpoints
  getMyLatestReport: async () => {
    const { data } = await api.get('/reports/my/latest');
    return data;
  },

  downloadMyLatestReportPdf: async () => {
    const response = await api.get('/reports/my/latest/pdf', { responseType: 'blob' });
    const filename = extractFilename(response.headers, 'mindcare-my-report.pdf');
    triggerBlobDownload(response.data, filename);
    return filename;
  },

  getMyReportHistory: async () => {
    const { data } = await api.get('/reports/my/history');
    return data;
  },

  getMyReportAccessLogs: async () => {
    const { data } = await api.get('/reports/my/access-logs');
    return data;
  },

  // Therapist endpoints
  listTherapistPatientReports: async () => {
    const { data } = await api.get('/reports/therapist/patients');
    return data;
  },

  getTherapistPatientReport: async (connectionId) => {
    const { data } = await api.get(`/reports/therapist/patients/${connectionId}`);
    return data;
  },

  downloadTherapistPatientReportPdf: async (connectionId) => {
    const response = await api.get(`/reports/therapist/patients/${connectionId}/pdf`, {
      responseType: 'blob',
    });
    const filename = extractFilename(response.headers, `patient-report-${connectionId}.pdf`);
    triggerBlobDownload(response.data, filename);
    return filename;
  },
};
