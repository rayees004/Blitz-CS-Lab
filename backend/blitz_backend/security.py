"""
Login brute-force lockout, Django Admin IP/URL helpers, and session revocation.
Uses the shared 'throttle' cache so counters work across all WSGI worker processes
without requiring extra external services or database migrations.
"""
import hashlib
import ipaddress
import logging

from django.conf import settings
from django.core.cache import caches

from .throttling import client_ip

logger = logging.getLogger(__name__)


def _cache():
    return caches['throttle']


def normalize_login_ident(ident):
    return (ident or '').strip().lower()


def _pair_key(ident, ip):
    digest = hashlib.sha256(f'{ident}|{ip}'.encode('utf-8')).hexdigest()
    return f'login_fail_pair:{digest}'


def _pair_lock_key(ident, ip):
    digest = hashlib.sha256(f'{ident}|{ip}'.encode('utf-8')).hexdigest()
    return f'login_lock_pair:{digest}'


def _account_key(ident):
    digest = hashlib.sha256(ident.encode('utf-8')).hexdigest()
    return f'login_fail_acct:{digest}'


def _account_lock_key(ident):
    digest = hashlib.sha256(ident.encode('utf-8')).hexdigest()
    return f'login_lock_acct:{digest}'


def is_login_locked(request, identifier):
    """
    Returns remaining lockout seconds if (identifier, ip) or identifier is locked,
    or None if login attempts are allowed.
    """
    limit = getattr(settings, 'LOGIN_FAILURE_LIMIT', 5)
    if not limit or limit <= 0:
        return None

    ident = normalize_login_ident(identifier)
    if not ident:
        return None

    ip = client_ip(request) or 'unknown'
    cache = _cache()
    lockout_seconds = getattr(settings, 'LOGIN_LOCKOUT_SECONDS', 900)

    if cache.get(_pair_lock_key(ident, ip)) or cache.get(_account_lock_key(ident)):
        return lockout_seconds
    return None


def record_login_failure(request, identifier):
    """
    Records a failed login attempt for (identifier, ip) and identifier.
    Locks (identifier, ip) after LOGIN_FAILURE_LIMIT failures (default 5)
    for LOGIN_LOCKOUT_SECONDS (default 15 minutes), and locks the identifier
    across IPs after 3x the limit to blunt distributed credential stuffing
    without letting one student lock out a shared classroom IP.
    """
    limit = getattr(settings, 'LOGIN_FAILURE_LIMIT', 5)
    if not limit or limit <= 0:
        return 0

    ident = normalize_login_ident(identifier)
    if not ident:
        return 0

    ip = client_ip(request) or 'unknown'
    lockout_seconds = getattr(settings, 'LOGIN_LOCKOUT_SECONDS', 900)
    cache = _cache()

    pair_key = _pair_key(ident, ip)
    pair_count = (cache.get(pair_key) or 0) + 1
    cache.set(pair_key, pair_count, timeout=lockout_seconds)

    acct_key = _account_key(ident)
    acct_count = (cache.get(acct_key) or 0) + 1
    cache.set(acct_key, acct_count, timeout=lockout_seconds)

    if pair_count >= limit:
        cache.set(_pair_lock_key(ident, ip), 1, timeout=lockout_seconds)
        _log_lockout(request, ident, ip, pair_count)
    elif acct_count >= max(limit * 3, 15):
        cache.set(_account_lock_key(ident), 1, timeout=lockout_seconds)
        _log_lockout(request, ident, ip, acct_count)

    return pair_count


def _log_lockout(request, ident, ip, attempts):
    logger.warning('Login lockout triggered for ident=%s ip=%s attempts=%s', ident, ip, attempts)
    try:
        from accounts.audit import record_audit_log
        record_audit_log(
            action_type='AUTH_LOGIN',
            description=f"Login temporarily locked after {attempts} failed attempts for '{ident}'.",
            request=request,
            target_entity='User',
            target_name=ident[:255],
            severity='WARNING',
            details={'attempts': attempts, 'lockout_seconds': getattr(settings, 'LOGIN_LOCKOUT_SECONDS', 900)},
            ip_address=ip if ip != 'unknown' else None,
        )
    except Exception:
        pass


def clear_login_failures(request, identifier):
    """Clears failure counters and lock markers on successful authentication."""
    ident = normalize_login_ident(identifier)
    if not ident:
        return
    ip = client_ip(request) or 'unknown'
    cache = _cache()
    cache.delete_many([
        _pair_key(ident, ip),
        _pair_lock_key(ident, ip),
        _account_key(ident),
        _account_lock_key(ident),
    ])


def is_admin_ip_allowed(request):
    """
    Checks whether request's client IP matches ADMIN_ALLOWED_IPS (exact IP or CIDR).
    When ADMIN_ALLOWED_IPS is empty, all IPs are permitted.
    """
    allowed = getattr(settings, 'ADMIN_ALLOWED_IPS', None) or []
    if not allowed:
        return True

    ip_str = client_ip(request)
    if not ip_str:
        return False

    try:
        addr = ipaddress.ip_address(ip_str)
    except ValueError:
        return False

    for entry in allowed:
        try:
            if '/' in entry:
                if addr in ipaddress.ip_network(entry, strict=False):
                    return True
            else:
                if addr == ipaddress.ip_address(entry):
                    return True
        except ValueError:
            continue
    return False


def get_django_admin_url(request):
    """Returns the full Django Admin URL for authorized platform admins only."""
    admin_path = getattr(settings, 'DJANGO_ADMIN_PATH', 'admin/').lstrip('/')
    base_url = getattr(settings, 'DJANGO_ADMIN_BASE_URL', '').strip().rstrip('/')
    if base_url:
        return f'{base_url}/{admin_path}'
    return request.build_absolute_uri(f'/{admin_path}')
