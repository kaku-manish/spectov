import apiClient from './apiClient';
import { SERVICE_STATUS, sanitizeClientError } from '../utils/formatters';

export const SERVICE_METADATA = {
  backend: {
    key: 'backend',
    displayName: 'FastAPI Backend',
    subtitle: 'Uvicorn ASGI API & Health Orchestrator',
    endpoint: '/api/health',
  },
  gemini: {
    key: 'gemini',
    displayName: 'Gemini AI',
    subtitle: 'Google GenAI SDK Connectivity & Extraction',
    endpoint: '/api/status/gemini',
  },
  neo4j: {
    key: 'neo4j',
    displayName: 'Neo4j Graph Database',
    subtitle: 'Official Neo4j Python Driver (Primary Store)',
    endpoint: '/api/status/neo4j',
  },
  chromadb: {
    key: 'chromadb',
    displayName: 'ChromaDB Vector Database',
    subtitle: 'Persistent Local Semantic Index',
    endpoint: '/api/status/chromadb',
  },
  embeddings: {
    key: 'embeddings',
    displayName: 'Embedding Model',
    subtitle: 'SentenceTransformers CPU Vector Encoder',
    endpoint: '/api/status/embeddings',
  },
};

export function createInitialServiceState(key, status = SERVICE_STATUS.CHECKING) {
  const meta = SERVICE_METADATA[key];
  return {
    service: key,
    display_name: meta.displayName,
    subtitle: meta.subtitle,
    endpoint: meta.endpoint,
    status,
    configured: false,
    available: false,
    latency_ms: null,
    checked_at: null,
    message:
      status === SERVICE_STATUS.CHECKING
        ? 'Running connectivity verification...'
        : 'Pending check.',
    error: null,
    details: {},
  };
}

export async function checkBackendHealth() {
  const startedAt = performance.now();
  try {
    const response = await apiClient.get('/api/health');
    const latency = Math.round((performance.now() - startedAt) * 100) / 100;
    const data = response.data;
    const isUp = Boolean(data?.backend_available);

    return {
      health: data,
      serviceStatus: {
        ...createInitialServiceState(
          'backend',
          isUp ? SERVICE_STATUS.CONNECTED : SERVICE_STATUS.ERROR
        ),
        configured: true,
        available: isUp,
        latency_ms: latency,
        checked_at: data?.timestamp || new Date().toISOString(),
        message: isUp
          ? 'FastAPI backend is online and responding normally.'
          : 'FastAPI backend returned an unexpected health payload.',
        error: isUp ? null : 'Backend health check reported unavailable.',
        details: {
          version: data?.version || 'Unavailable',
          environment: data?.environment || 'Unavailable',
          phase: data?.phase || 'Phase 3.1',
        },
      },
    };
  } catch (error) {
    const latency = Math.round((performance.now() - startedAt) * 100) / 100;
    return {
      health: null,
      serviceStatus: {
        ...createInitialServiceState('backend', SERVICE_STATUS.DISCONNECTED),
        configured: true,
        available: false,
        latency_ms: error?.response ? latency : null,
        checked_at: new Date().toISOString(),
        message: 'Unable to reach FastAPI backend.',
        error: sanitizeClientError(
          error,
          'FastAPI server is offline or unreachable at the configured API base URL.'
        ),
        details: {},
      },
    };
  }
}

export async function checkSingleService(serviceKey, { force = false } = {}) {
  const meta = SERVICE_METADATA[serviceKey];
  if (!meta) {
    throw new Error(`Unknown service key: ${serviceKey}`);
  }
  if (serviceKey === 'backend') {
    const result = await checkBackendHealth();
    return result.serviceStatus;
  }

  try {
    const params = force && serviceKey === 'gemini' ? { refresh: true } : undefined;
    const response = await apiClient.get(meta.endpoint, params ? { params } : undefined);
    const payload = response.data;
    return {
      ...createInitialServiceState(serviceKey, payload.status),
      ...payload,
      subtitle: meta.subtitle,
      endpoint: meta.endpoint,
    };
  } catch (error) {
    const isNetworkDrop = !error?.response;
    return {
      ...createInitialServiceState(
        serviceKey,
        isNetworkDrop ? SERVICE_STATUS.DISCONNECTED : SERVICE_STATUS.ERROR
      ),
      configured: !isNetworkDrop,
      available: false,
      latency_ms: null,
      checked_at: new Date().toISOString(),
      message: isNetworkDrop
        ? 'Backend unreachable for service verification.'
        : `${meta.displayName} verification endpoint failed.`,
      error: sanitizeClientError(
        error,
        'Cannot verify service because the FastAPI backend is unreachable.'
      ),
      details: {},
    };
  }
}

export async function fetchIndexStatus() {
  const response = await apiClient.get('/api/index/status');
  return response.data;
}

export async function triggerIndexBackfill() {
  const response = await apiClient.post('/api/index/backfill');
  return response.data;
}

export async function testAllConnections({ force = false } = {}) {
  const [
    backendResult,
    geminiStatus,
    neo4jStatus,
    chromaStatus,
    embeddingsStatus,
    indexStatus,
  ] = await Promise.all([
    checkBackendHealth(),
    checkSingleService('gemini', { force }),
    checkSingleService('neo4j', { force }),
    checkSingleService('chromadb', { force }),
    checkSingleService('embeddings', { force }),
    fetchIndexStatus().catch(() => null),
  ]);

  return {
    health: backendResult.health,
    services: {
      backend: backendResult.serviceStatus,
      gemini: geminiStatus,
      neo4j: neo4jStatus,
      chromadb: chromaStatus,
      embeddings: embeddingsStatus,
    },
    indexStatus,
  };
}
