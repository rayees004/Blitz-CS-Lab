"""
Custom DRF authentication classes.
"""
from rest_framework.authentication import SessionAuthentication


class CookieSessionAuthentication(SessionAuthentication):
    """
    SessionAuthentication that advertises an authentication scheme header so
    unauthenticated requests receive HTTP 401 Unauthorized (instead of 403),
    preserving consistent API semantics and frontend 401 expiry handling.
    """

    def authenticate_header(self, request):
        return 'Session'
