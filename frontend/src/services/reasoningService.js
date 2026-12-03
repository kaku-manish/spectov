import apiClient from './apiClient';

export async function evaluateReasoning(payload) {
  const { data } = await apiClient.post('/reasoning/evaluate', payload);
  return data;
}

export async function getReasoningPolicies() {
  const { data } = await apiClient.get('/reasoning/policies');
  return data;
}

export async function evaluatePendingMemories(limit = 50) {
  const { data } = await apiClient.get('/reasoning/pending', { params: { limit } });
  return data;
}

export async function getMemoryConfidence(memoryId) {
  const { data } = await apiClient.get(`/memory/${memoryId}/confidence`);
  return data;
}

export async function getMemoryImpact(memoryId, maxDepth = null) {
  const params = maxDepth ? { max_depth: maxDepth } : {};
  const { data } = await apiClient.get(`/memory/${memoryId}/impact`, { params });
  return data;
}

export async function listDecisions(params = {}) {
  const { data } = await apiClient.get('/decisions', { params });
  return data;
}

export async function getDecision(decisionId) {
  const { data } = await apiClient.get(`/decisions/${decisionId}`);
  return data;
}

export async function applyDecision(decisionId, payload) {
  const { data } = await apiClient.post(`/decisions/${decisionId}/apply`, payload);
  return data;
}

export async function evaluateConflict(conflictId) {
  const { data } = await apiClient.get(`/conflicts/${conflictId}/evaluate`);
  return data;
}

export async function resolveConflict(conflictId, payload) {
  const { data } = await apiClient.post(`/conflicts/${conflictId}/resolve`, payload);
  return data;
}
