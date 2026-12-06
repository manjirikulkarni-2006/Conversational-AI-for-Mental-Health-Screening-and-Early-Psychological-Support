import api from './api';

export const chatService = {
  sendMessage: async (message, conversationId = null) => {
    const { data } = await api.post('/chat/message', {
      message,
      conversation_id: conversationId,
    });
    return data;
  },
  listConversations: async () => {
    const { data } = await api.get('/chat/conversations');
    return data;
  },
  getConversation: async (id) => {
    const { data } = await api.get(`/chat/conversations/${id}`);
    return data;
  },
  deleteConversation: async (id) => {
    const { data } = await api.delete(`/chat/conversations/${id}`);
    return data;
  },
  submitSafetyCheckin: async (conversationId, checkinStatus, messageId = null) => {
    const { data } = await api.post(`/chat/conversations/${conversationId}/safety-checkin`, {
      checkin_status: checkinStatus,
      message_id: messageId,
    });
    return data;
  },
};
