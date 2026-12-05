"""
Signal handlers to track Django Admin login failures and clear lockouts on success
without double-counting DRF /api/auth/login/ requests.
"""
from django.contrib.auth.signals import user_logged_in, user_login_failed
from django.dispatch import receiver

from blitz_backend.security import clear_login_failures, record_login_failure


@receiver(user_login_failed)
def on_user_login_failed(sender, credentials, request=None, **kwargs):
    if not request or getattr(request, '_api_login_handled', False):
        return
    username = (credentials or {}).get('username', '')
    record_login_failure(request, username)


@receiver(user_logged_in)
def on_user_logged_in(sender, request=None, user=None, **kwargs):
    if not request or getattr(request, '_api_login_handled', False):
        return
    username = getattr(user, 'username', '')
    clear_login_failures(request, username)
