import { useCallback, useEffect, useRef, useState } from 'react';
import { fetchDashboard } from '../services/memoryService';
import {
  checkBackendHealth,
  checkSingleService,
  createInitialServiceState,
  fetchIndexStatus,
  testAllConnections,
} from '../services/statusService';
import { SERVICE_STATUS } from '../utils/formatters';

function buildCheckingState() {
  return {
    backend: createInitialServiceState('backend', SERVICE_STATUS.CHECKING),
    gemini: createInitialServiceState('gemini', SERVICE_STATUS.CHECKING),
    neo4j: createInitialServiceState('neo4j', SERVICE_STATUS.CHECKING),
    chromadb: createInitialServiceState('chromadb', SERVICE_STATUS.CHECKING),
    embeddings: createInitialServiceState('embeddings', SERVICE_STATUS.CHECKING),
  };
}

const DEFAULT_DASHBOARD = {
  counts: {
    total_memories: 0,
    current_memories: 0,
    historical_memories: 0,
    disputed_memories: 0,
    pending_review_memories: 0,
    scheduled_memories: 0,
    rejected_memories: 0,
    archived_memories: 0,
    total_entities: 0,
    total_sources: 0,
    open_conflicts: 0,
    total_conflicts: 0,
    total_graph_relationships: 0,
  },
  recent_activity: [],
  database_available: false,
  database_message: null,
  vector_collection: {},
  indexing_summary: {
    indexed_count: 0,
    pending_index_count: 0,
    failed_index_count: 0,
    stale_in_chroma_count: 0,
    orphaned_in_chroma_count: 0,
  },
  analysis_metrics: {
    total_analysis_requests: 0,
    successful_analyses: 0,
    total_extracted_facts: 0,
    average_extraction_latency_ms: 0,
    recent_analyses: [],
  },
};

export function useSystemStatus() {
  const [services, setServices] = useState(buildCheckingState);
  const [health, setHealth] = useState(null);
  const [dashboard, setDashboard] = useState(DEFAULT_DASHBOARD);
  const [indexStatus, setIndexStatus] = useState(null);
  const [isChecking, setIsChecking] = useState(true);
  const [isLoadingDashboard, setIsLoadingDashboard] = useState(true);
  const [checkingServices, setCheckingServices] = useState({});
  const [lastUpdated, setLastUpdated] = useState(null);
  const mountedRef = useRef(true);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const refreshDashboard = useCallback(async () => {
    setIsLoadingDashboard(true);
    try {
      const [data, idxData] = await Promise.all([
        fetchDashboard(),
        fetchIndexStatus().catch(() => null),
      ]);
      if (mountedRef.current) {
        setDashboard(data);
        if (idxData) {
          setIndexStatus(idxData);
        }
      }
      return data;
    } catch {
      if (mountedRef.current) {
        setDashboard({
          ...DEFAULT_DASHBOARD,
          database_available: false,
          database_message: 'Backend API server is unreachable.',
        });
      }
      return null;
    } finally {
      if (mountedRef.current) {
        setIsLoadingDashboard(false);
      }
    }
  }, []);

  const refreshAll = useCallback(
    async (options) => {
      const force =
        typeof options?.force === 'boolean'
          ? options.force
          : Boolean(options && typeof options === 'object' && options.type === 'click');
      setIsChecking(true);
      setServices((prev) => ({
        backend: { ...prev.backend, status: SERVICE_STATUS.CHECKING, error: null },
        gemini: { ...prev.gemini, status: SERVICE_STATUS.CHECKING, error: null },
        neo4j: { ...prev.neo4j, status: SERVICE_STATUS.CHECKING, error: null },
        chromadb: { ...prev.chromadb, status: SERVICE_STATUS.CHECKING, error: null },
        embeddings: {
          ...(prev.embeddings || createInitialServiceState('embeddings')),
          status: SERVICE_STATUS.CHECKING,
          error: null,
        },
      }));

      const [result] = await Promise.all([
        testAllConnections({ force }),
        refreshDashboard(),
      ]);
      if (!mountedRef.current) {
        return result;
      }

      setHealth(result.health);
      setServices(result.services);
      if (result.indexStatus) {
        setIndexStatus(result.indexStatus);
      }
      setLastUpdated(new Date().toISOString());
      setIsChecking(false);
      return result;
    },
    [refreshDashboard]
  );

  const testService = useCallback(async (serviceKey) => {
    setCheckingServices((prev) => ({ ...prev, [serviceKey]: true }));
    setServices((prev) => ({
      ...prev,
      [serviceKey]: {
        ...prev[serviceKey],
        status: SERVICE_STATUS.CHECKING,
        error: null,
      },
    }));

    if (serviceKey === 'backend') {
      const result = await checkBackendHealth();
      if (!mountedRef.current) {
        return result.serviceStatus;
      }
      setHealth(result.health);
      setServices((prev) => ({
        ...prev,
        backend: result.serviceStatus,
      }));
      setCheckingServices((prev) => ({ ...prev, [serviceKey]: false }));
      setLastUpdated(new Date().toISOString());
      return result.serviceStatus;
    }

    const updated = await checkSingleService(serviceKey, { force: true });
    if (!mountedRef.current) {
      return updated;
    }
    setServices((prev) => ({
      ...prev,
      [serviceKey]: updated,
    }));
    setCheckingServices((prev) => ({ ...prev, [serviceKey]: false }));
    setLastUpdated(new Date().toISOString());
    return updated;
  }, []);

  useEffect(() => {
    refreshAll({ force: false });
  }, [refreshAll]);

  return {
    services,
    health,
    dashboard,
    indexStatus,
    isChecking,
    isLoadingDashboard,
    checkingServices,
    lastUpdated,
    refreshAll,
    refreshDashboard,
    testService,
  };
}
