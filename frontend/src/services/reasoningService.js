import apiClient from './apiClient';

export async function evaluateReasoning(payload) {
  const { data } = await apiClient.post('/api/reasoning/evaluate', payload);
  return data;
}

export async function getReasoningPolicies() {
  const { data } = await apiClient.get('/api/reasoning/policies');
  return data;
}

export async function evaluatePendingMemories(limit = 50) {
  const { data } = await apiClient.get('/api/reasoning/pending', { params: { limit } });
  return data;
}

export async function getMemoryConfidence(memoryId) {
  const { data } = await apiClient.get(`/api/memory/${memoryId}/confidence`);
  return data;
}

export async function getMemoryImpact(memoryId, maxDepth = null) {
  const params = maxDepth ? { max_depth: maxDepth } : {};
  const { data } = await apiClient.get(`/api/memory/${memoryId}/impact`, { params });
  return data;
}

export async function listDecisions(params = {}) {
  const { data } = await apiClient.get('/api/decisions', { params });
  return data;
}

export async function getDecision(decisionId) {
  const { data } = await apiClient.get(`/api/decisions/${decisionId}`);
  return data;
}

export async function applyDecision(decisionId, payload) {
  const { data } = await apiClient.post(`/api/decisions/${decisionId}/apply`, payload);
  return data;
}

export async function evaluateConflict(conflictId) {
  const { data } = await apiClient.get(`/api/conflicts/${conflictId}/evaluate`);
  return data;
}

export async function resolveConflict(conflictId, payload) {
  const { data } = await apiClient.post(`/api/conflicts/${conflictId}/resolve`, payload);
  return data;
}
