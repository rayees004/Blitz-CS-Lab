"""
Security middleware for Django Admin IP allowlisting, brute-force lockout,
and mandatory User Agreement & Acceptable Use Policy enforcement.
"""
from django.conf import settings
from django.http import HttpResponse, HttpResponseForbidden, JsonResponse

from accounts.models import CURRENT_POLICY_VERSION

from .security import is_admin_ip_allowed, is_login_locked


class PolicyAcceptanceMiddleware:
    """
    Blocks authenticated API usage until the user has accepted the current
    User Agreement & Acceptable Use Policy, while leaving auth, session-check,
    policy-acceptance, and deploy-webhook endpoints reachable.
    """

    EXEMPT_PATHS = frozenset({
        '/api/auth/login/',
        '/api/login/',
        '/api/auth/logout/',
        '/api/logout/',
        '/api/auth/me/',
        '/api/me/',
        '/api/auth/accept-policy/',
        '/api/accept-policy/',
        '/api/webhook/github-deploy/',
    })

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path_info or ''
        if (
            getattr(settings, 'ENFORCE_POLICY_ACCEPTANCE', True)
            and path.startswith('/api/')
            and path not in self.EXEMPT_PATHS
            and getattr(request, 'user', None) is not None
            and request.user.is_authenticated
            and not request.user.has_accepted_current_policy
        ):
            return JsonResponse(
                {
                    'detail': 'You must accept the Cyber E-Lab User Agreement & Acceptable Use Policy before using the platform.',
                    'code': 'policy_not_accepted',
                    'policy_version': CURRENT_POLICY_VERSION,
                },
                status=403,
            )

        return self.get_response(request)


class AdminSecurityMiddleware:
    """
    Enforces optional IP allowlisting on the Django Admin path and blocks
    repeated failed login attempts on Django Admin's login form.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        admin_prefix = '/' + getattr(settings, 'DJANGO_ADMIN_PATH', 'admin/').lstrip('/')
        path = request.path_info or ''

        if path.startswith(admin_prefix):
            if not is_admin_ip_allowed(request):
                return HttpResponseForbidden('Access denied.')

            admin_login_path = admin_prefix.rstrip('/') + '/login/'
            if request.method == 'POST' and path == admin_login_path:
                username = request.POST.get('username', '')
                retry_after = is_login_locked(request, username)
                if retry_after:
                    return HttpResponse(
                        'Too many failed login attempts. Please try again later.',
                        status=429,
                        headers={'Retry-After': str(retry_after)},
                    )

        return self.get_response(request)
