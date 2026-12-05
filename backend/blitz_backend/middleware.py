"""
Security middleware for Django Admin IP allowlisting and brute-force lockout.
"""
from django.conf import settings
from django.http import HttpResponse, HttpResponseForbidden

from .security import is_admin_ip_allowed, is_login_locked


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
