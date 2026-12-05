import {
  clearAuthSession,
  fetchCurrentSession,
  getCsrfToken,
  notifyAuthExpired,
  notifyPolicyRequired,
} from './auth';

// Backend and API URLs configured via Vite environment variables (.env)
export const API_BASE =
  import.meta.env.VITE_API_URL ||
  (import.meta.env.VITE_BACKEND_URL
    ? `${import.meta.env.VITE_BACKEND_URL.replace(/\/+$/, '')}/api`
    : import.meta.env.PROD
      ? 'https://backend.decodexe.com/api'
      : '/api');

const SAFE_METHODS = new Set(['GET', 'HEAD', 'OPTIONS', 'TRACE']);

/**
 * Returns standard request headers including CSRF token for cookie-authenticated requests.
 * @param {boolean} isMultipart
 * @returns {Record<string, string>}
 */
export function authHeaders(isMultipart = false) {
  const headers = {};
  if (!isMultipart) {
    headers['Content-Type'] = 'application/json';
  }
  const csrf = getCsrfToken();
  if (csrf) {
    headers['X-CSRFToken'] = csrf;
  }
  return headers;
}

/**
 * Centralized response handler.
 * Checks for 401 Unauthorized responses, clears session state, and notifies app to show login.
 * @param {Response} res
 * @returns {Promise<any>}
 */
export async function handleApiResponse(res) {
  const data = await res.json().catch(() => ({}));

  if (res.status === 401) {
    clearAuthSession();
    notifyAuthExpired();
    const msg = data.detail || 'Session expired. Please log in again.';
    throw new Error(msg);
  }

  if (res.status === 403 && data?.code === 'policy_not_accepted') {
    notifyPolicyRequired();
  }

  if (!res.ok) {
    const msg =
      data.detail ||
      (data.non_field_errors && data.non_field_errors[0]) ||
      'An error occurred. Please try again.';
    throw new Error(msg);
  }

  return data;
}

/**
 * Authenticated fetch helper using HttpOnly session cookies (credentials: 'include')
 * and X-CSRFToken protection on state-changing requests.
 */
export async function apiFetch(endpoint, options = {}) {
  const isMultipart = typeof FormData !== 'undefined' && options.body instanceof FormData;
  const method = (options.method || 'GET').toUpperCase();
  const url = endpoint.startsWith('http') ? endpoint : `${API_BASE}${endpoint.startsWith('/') ? '' : '/'}${endpoint}`;

  if (!SAFE_METHODS.has(method) && !getCsrfToken()) {
    await fetchCurrentSession();
  }

  const headers = {
    ...authHeaders(isMultipart),
    ...(options.headers || {}),
  };
  if (SAFE_METHODS.has(method)) {
    delete headers['X-CSRFToken'];
  }

  const response = await fetch(url, {
    ...options,
    method,
    credentials: 'include',
    headers,
  });

  return handleApiResponse(response);
}
