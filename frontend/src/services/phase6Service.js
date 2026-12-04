import apiClient from './apiClient';

/** Fetch non-sensitive runtime configuration & policy thresholds (Phase 6 Settings). */
export async function getRuntimeSettings() {
  const { data } = await apiClient.get('/api/settings/runtime');
  return data;
}

/** Fetch latest cached Phase 4 & Phase 5 evaluation metrics (returns status: "not_evaluated" until executed). */
export async function getLatestEvaluation() {
  const { data } = await apiClient.get('/api/evaluation/latest');
  return data;
}

/** Execute real Phase 4 & Phase 5 (or full Phase 7) benchmark suites in isolated stores. */
export async function runEvaluationBenchmarks(scope = 'quick') {
  const { data } = await apiClient.post(
    `/api/evaluation/run?scope=${encodeURIComponent(scope)}`,
    {},
    { timeout: scope === 'phase7' ? 240000 : 120000 }
  );
  return data;
}

/** Export evaluation summary in json, csv, or markdown format. */
export async function exportEvaluationResults(format = 'json') {
  const response = await apiClient.get(
    `/api/evaluation/export?format=${encodeURIComponent(format)}`,
    { responseType: 'blob' }
  );
  return response.data;
}

/** Create a strictly isolated Live Demo Lab session. */
export async function createDemoSession(label = 'Interactive Demo Session') {
  const { data } = await apiClient.post('/api/demo/sessions', { label });
  return data;
}

/** Fetch live snapshot (counts, memories, conflicts, decisions, graph, timeline, history) of an isolated demo session. */
export async function getDemoSession(sessionId) {
  const { data } = await apiClient.get(`/api/demo/sessions/${encodeURIComponent(sessionId)}`);
  return data;
}

/** Analyze a natural-language claim inside the isolated demo namespace. */
export async function analyzeDemoMemory(sessionId, payload) {
  const { data } = await apiClient.post(
    `/api/demo/sessions/${encodeURIComponent(sessionId)}/analyze`,
    payload,
    { timeout: 45000 }
  );
  return data;
}

/** Confirm analyzed facts inside the isolated demo namespace. */
export async function confirmDemoMemory(sessionId, payload) {
  const { data } = await apiClient.post(
    `/api/demo/sessions/${encodeURIComponent(sessionId)}/confirm`,
    payload
  );
  return data;
}

/** Ask a memory-grounded question inside the isolated demo namespace. */
export async function askDemoQuestion(sessionId, payload) {
  const { data } = await apiClient.post(
    `/api/demo/sessions/${encodeURIComponent(sessionId)}/ask`,
    payload,
    { timeout: 45000 }
  );
  return data;
}

/** Reset ONLY the isolated demo session namespace back to initial synthetic baseline. */
export async function resetDemoSession(sessionId) {
  const { data } = await apiClient.post(
    `/api/demo/sessions/${encodeURIComponent(sessionId)}/reset`
  );
  return data;
}
