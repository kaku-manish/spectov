import apiClient from './apiClient';

export async function fetchDashboard() {
  const response = await apiClient.get('/api/dashboard');
  return response.data;
}

export async function fetchMemories(params = {}) {
  const cleanParams = Object.fromEntries(
    Object.entries(params).filter(
      ([, v]) => v !== '' && v !== null && v !== undefined
    )
  );
  const response = await apiClient.get('/api/memory/all', { params: cleanParams });
  return response.data;
}

export async function fetchMemoryById(memoryId) {
  const response = await apiClient.get(`/api/memory/${encodeURIComponent(memoryId)}`);
  return response.data;
}

export async function createMemory(payload) {
  const response = await apiClient.post('/api/memory/add', payload);
  return response.data;
}

export async function updateMemoryMetadata(memoryId, payload) {
  const response = await apiClient.patch(
    `/api/memory/${encodeURIComponent(memoryId)}`,
    payload
  );
  return response.data;
}

export async function archiveMemory(memoryId, reason = 'Archived from Memory Explorer') {
  const response = await apiClient.delete(
    `/api/memory/${encodeURIComponent(memoryId)}`,
    { params: { reason } }
  );
  return response.data;
}

export async function supersedeMemory(memoryId, payload) {
  const response = await apiClient.post(
    `/api/memory/${encodeURIComponent(memoryId)}/supersede`,
    payload
  );
  return response.data;
}

export async function fetchMemoryHistory(memoryId) {
  const response = await apiClient.get(
    `/api/memory/${encodeURIComponent(memoryId)}/history`
  );
  return response.data;
}

export async function fetchMemoryEvents(memoryId) {
  const response = await apiClient.get(
    `/api/memory/${encodeURIComponent(memoryId)}/events`
  );
  return response.data;
}

export async function fetchEntities(params = {}) {
  const response = await apiClient.get('/api/entities', { params });
  return response.data;
}

export async function createEntity(payload) {
  const response = await apiClient.post('/api/entities', payload);
  return response.data;
}

export async function createDependency(entityId, payload) {
  const response = await apiClient.post(
    `/api/entities/${encodeURIComponent(entityId)}/dependencies`,
    payload
  );
  return response.data;
}

export async function fetchDependencies(entityId) {
  const response = await apiClient.get(
    `/api/entities/${encodeURIComponent(entityId)}/dependencies`
  );
  return response.data;
}

export async function fetchSources() {
  const response = await apiClient.get('/api/sources');
  return response.data;
}

export async function createSource(payload) {
  const response = await apiClient.post('/api/sources', payload);
  return response.data;
}

export async function fetchConflicts(params = {}) {
  const cleanParams = Object.fromEntries(
    Object.entries(params).filter(
      ([, v]) => v !== '' && v !== null && v !== undefined
    )
  );
  const response = await apiClient.get('/api/conflicts', { params: cleanParams });
  return response.data;
}

export async function registerConflict(payload) {
  const response = await apiClient.post('/api/conflicts', payload);
  return response.data;
}

export async function fetchGraph(entityId = null) {
  const endpoint = entityId
    ? `/api/graph/${encodeURIComponent(entityId)}`
    : '/api/graph';
  const response = await apiClient.get(endpoint);
  return response.data;
}

export async function fetchTimeline(entityId, context = null) {
  const params = context ? { context } : {};
  const response = await apiClient.get(
    `/api/timeline/${encodeURIComponent(entityId)}`,
    { params }
  );
  return response.data;
}

export async function analyzeMemory(payload) {
  const response = await apiClient.post('/api/memory/analyze', payload);
  return response.data;
}

export async function confirmMemoryAnalysis(payload) {
  const response = await apiClient.post('/api/memory/confirm', payload);
  return response.data;
}

export async function fetchAnalysisSession(analysisId) {
  const response = await apiClient.get(
    `/api/analysis/${encodeURIComponent(analysisId)}`
  );
  return response.data;
}

export async function semanticSearch(payload) {
  const response = await apiClient.post('/api/search/semantic', payload);
  return response.data;
}

export async function findRelatedMemories(payload) {
  const response = await apiClient.post('/api/search/related', payload);
  return response.data;
}

export async function resolveEntity(payload) {
  const response = await apiClient.post('/api/entities/resolve', payload);
  return response.data;
}
