import { API_BASE } from './client';

let inMemoryCsrfToken = null;

export function getCsrfToken() {
  return inMemoryCsrfToken;
}

export function setCsrfToken(token) {
  inMemoryCsrfToken = token || null;
}

export function clearLegacyStorage() {
  try {
    localStorage.removeItem('blitz_token');
    localStorage.removeItem('blitz_user');
  } catch {
    // Ignore storage access errors
  }
}

export function clearAuthSession() {
  inMemoryCsrfToken = null;
  clearLegacyStorage();
}

export function notifyAuthExpired() {
  window.dispatchEvent(new CustomEvent('blitz:auth_expired'));
}

export function notifyPolicyRequired() {
  window.dispatchEvent(new CustomEvent('blitz:policy_required'));
}

function attachAdminUrl(data) {
  if (!data?.user) return null;
  return data.admin_url ? { ...data.user, admin_url: data.admin_url } : data.user;
}

export async function loginUser(identifier, password) {
  const payload = {
    email: identifier.includes('@') ? identifier.trim() : '',
    username: identifier.trim(),
    password,
  };

  const response = await fetch(`${API_BASE}/auth/login/`, {
    method: 'POST',
    credentials: 'include',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(payload),
  });

  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    const errorMsg =
      data.detail ||
      (data.non_field_errors && data.non_field_errors[0]) ||
      'Invalid credentials.';
    throw new Error(errorMsg);
  }

  clearLegacyStorage();
  setCsrfToken(data.csrf_token || null);

  return {
    ...data,
    user: attachAdminUrl(data),
  };
}

export async function logoutUser() {
  const csrf = getCsrfToken();
  try {
    const headers = { 'Content-Type': 'application/json' };
    if (csrf) {
      headers['X-CSRFToken'] = csrf;
    }
    await fetch(`${API_BASE}/auth/logout/`, {
      method: 'POST',
      credentials: 'include',
      headers,
    });
  } catch {
    // Ignore network errors on logout
  } finally {
    clearAuthSession();
  }
}

/**
 * Checks whether the browser holds a valid HttpOnly session cookie on the backend
 * and hydrates the in-memory CSRF token and current user profile.
 */
export async function fetchCurrentSession() {
  try {
    const res = await fetch(`${API_BASE}/auth/me/`, {
      credentials: 'include',
      headers: {
        'Content-Type': 'application/json',
      },
    });

    if (res.status === 401) {
      clearAuthSession();
      return { valid: false, user: null };
    }

    if (!res.ok) {
      return { valid: false, user: null };
    }

    const data = await res.json().catch(() => ({}));
    setCsrfToken(data.csrf_token || null);
    return {
      valid: Boolean(data.user),
      user: attachAdminUrl(data),
    };
  } catch {
    return { valid: false, networkError: true, user: null };
  }
}

export async function acceptUserPolicy() {
  if (!getCsrfToken()) {
    await fetchCurrentSession();
  }
  const csrf = getCsrfToken();
  const headers = { 'Content-Type': 'application/json' };
  if (csrf) {
    headers['X-CSRFToken'] = csrf;
  }

  const response = await fetch(`${API_BASE}/auth/accept-policy/`, {
    method: 'POST',
    credentials: 'include',
    headers,
    body: JSON.stringify({ accepted: true }),
  });

  const data = await response.json().catch(() => ({}));
  if (response.status === 401) {
    clearAuthSession();
    notifyAuthExpired();
    throw new Error(data.detail || 'Session expired. Please log in again.');
  }
  if (!response.ok) {
    throw new Error(data.detail || 'Unable to record policy acceptance. Please try again.');
  }

  setCsrfToken(data.csrf_token || csrf || null);
  return {
    ...data,
    user: attachAdminUrl(data),
  };
}

export async function checkTokenValidity() {
  const result = await fetchCurrentSession();
  return result.valid;
}
