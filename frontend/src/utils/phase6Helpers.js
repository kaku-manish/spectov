import { sanitizeClientError } from './formatters';

/** Extract the clearest sanitized error string across Axios timeouts, FastAPI domain errors, and network failures. */
export function formatErrorDetails(err, fallback = 'Operation could not be completed.') {
  if (!err) return fallback;
  if (err.code === 'ECONNABORTED' || String(err.message || '').toLowerCase().includes('timeout')) {
    return 'Request timed out waiting for the backend service. Please retry.';
  }
  if (err.response?.data?.detail && typeof err.response.data.detail === 'string') {
    return err.response.data.detail;
  }
  if (err.response?.data?.message && typeof err.response.data.message === 'string') {
    return err.response.data.message;
  }
  return sanitizeClientError(err) || fallback;
}

/** Format ISO date or timestamp safely without inventing invalid dates. */
export function formatShortDate(val) {
  if (!val) return '—';
  const s = String(val);
  if (/^\d{4}-\d{2}-\d{2}/.test(s)) return s.slice(0, 10);
  const parsed = new Date(s);
  if (Number.isNaN(parsed.getTime())) return s;
  return parsed.toISOString().slice(0, 10);
}
