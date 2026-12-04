import apiClient from './apiClient';

export async function askQuestion(payload) {
  const { data } = await apiClient.post('/api/query', payload, {
    timeout: 30000,
  });
  return data;
}

export async function retrieveEvidence(payload) {
  const { data } = await apiClient.post('/api/query/retrieve', payload, {
    timeout: 20000,
  });
  return data;
}

export async function fetchQueryTrace(queryId) {
  const { data } = await apiClient.get(
    `/api/query/${encodeURIComponent(queryId)}/trace`
  );
  return data;
}

export async function fetchMemoryEvidence(memoryId) {
  const { data } = await apiClient.get(
    `/api/memory/${encodeURIComponent(memoryId)}/evidence`
  );
  return data;
}

export async function createConversation(title = null) {
  const { data } = await apiClient.post('/api/conversations', { title });
  return data;
}

export async function listConversations() {
  const { data } = await apiClient.get('/api/conversations');
  return data;
}

export async function fetchConversation(conversationId) {
  const { data } = await apiClient.get(
    `/api/conversations/${encodeURIComponent(conversationId)}`
  );
  return data;
}

export async function sendConversationMessage(conversationId, payload) {
  const { data } = await apiClient.post(
    `/api/conversations/${encodeURIComponent(conversationId)}/messages`,
    payload,
    { timeout: 30000 }
  );
  return data;
}

export async function deleteConversation(conversationId) {
  const { data } = await apiClient.delete(
    `/api/conversations/${encodeURIComponent(conversationId)}`
  );
  return data;
}
