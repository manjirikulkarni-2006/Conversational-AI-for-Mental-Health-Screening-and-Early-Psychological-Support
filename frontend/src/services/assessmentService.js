import api from './api';

export const assessmentService = {
  start: async (assessmentType) => {
    const { data } = await api.post('/assessments/start', {
      assessment_type: assessmentType,
    });
    return data;
  },
  answer: async (assessmentId, questionIndex, responseValue) => {
    const { data } = await api.post(`/assessments/${assessmentId}/answer`, {
      question_index: questionIndex,
      response_value: responseValue,
    });
    return data;
  },
  complete: async (assessmentId) => {
    const { data } = await api.post(`/assessments/${assessmentId}/complete`);
    return data;
  },
  history: async () => {
    const { data } = await api.get('/assessments/history');
    return data;
  },
  getById: async (assessmentId) => {
    const { data } = await api.get(`/assessments/${assessmentId}`);
    return data;
  },
};
