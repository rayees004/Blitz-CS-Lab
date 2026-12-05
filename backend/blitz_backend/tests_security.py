"""
Tests verifying penetration test remediations:
- Django Admin login brute-force lockout
- Password change session revocation
- Host header validation
- GitHub deploy webhook compatibility
"""
from django.conf import settings
from django.core.cache import caches
from django.test import TestCase, override_settings
from rest_framework import status
from rest_framework.test import APIClient

from accounts.models import User

TEST_CACHE = {
    'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'},
    'throttle': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache', 'LOCATION': 'security-tests'},
}


@override_settings(CACHES=TEST_CACHE)
class SecurityRemediationTests(TestCase):
    def setUp(self):
        caches['throttle'].clear()
        self.admin = User.objects.create_user(
            username='secadmin', email='secadmin@blitzcyberlab.io', password='Admin#Pass2026', user_type='admin'
        )
        self.student = User.objects.create_user(
            username='secstudent', email='secstudent@blitzcyberlab.io', password='Student#Pass2026', user_type='student'
        )

    def test_django_admin_login_locks_after_five_failures(self):
        login_path = '/' + settings.DJANGO_ADMIN_PATH.lstrip('/') + 'login/'
        for _ in range(5):
            res = self.client.post(
                login_path,
                {'username': 'secadmin', 'password': 'WrongPassword'},
                REMOTE_ADDR='198.51.100.77',
            )
            self.assertEqual(res.status_code, status.HTTP_200_OK)

        locked = self.client.post(
            login_path,
            {'username': 'secadmin', 'password': 'Admin#Pass2026'},
            REMOTE_ADDR='198.51.100.77',
        )
        self.assertEqual(locked.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertIn('Retry-After', locked)

    def test_password_change_revokes_active_cookie_sessions(self):
        student_client = APIClient()
        login_res = student_client.post('/api/auth/login/', {
            'email': 'secstudent@blitzcyberlab.io',
            'password': 'Student#Pass2026',
        }, format='json')
        self.assertEqual(login_res.status_code, status.HTTP_200_OK)
        self.assertEqual(student_client.get('/api/auth/me/').status_code, status.HTTP_200_OK)

        admin_client = APIClient()
        admin_client.force_authenticate(self.admin)
        pw_res = admin_client.post(
            f'/api/students/{self.student.id}/set-password/',
            {'password': 'NewStudent#2026', 'confirm_password': 'NewStudent#2026'},
            format='json',
        )
        self.assertEqual(pw_res.status_code, status.HTTP_200_OK)
        self.assertEqual(student_client.get('/api/auth/me/').status_code, status.HTTP_401_UNAUTHORIZED)

    def test_unknown_host_header_rejected(self):
        with override_settings(ALLOWED_HOSTS=['decodexe.com', 'backend.decodexe.com']):
            res = self.client.get('/api/auth/me/', HTTP_HOST='evil.attacker.com')
            self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_deploy_webhook_unaffected_by_session_auth_or_csrf(self):
        res = self.client.get('/api/webhook/github-deploy/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.json()['status'], 'ok')
