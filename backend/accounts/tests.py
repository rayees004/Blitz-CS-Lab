from django.conf import settings
from django.core.cache import caches
from django.test import TestCase, override_settings
from rest_framework.test import APIClient
from rest_framework import status
from accounts.models import AuditLog, User

TEST_THROTTLE_CACHE = {
    'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'},
    'throttle': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache', 'LOCATION': 'accounts-tests'},
}


@override_settings(CACHES=TEST_THROTTLE_CACHE)
class AuthApiTests(TestCase):
    def setUp(self):
        caches['throttle'].clear()
        self.client = APIClient()
        self.admin = User.objects.create_user(
            username='admin',
            email='admin@blitzcyberlab.io',
            password='Admin@12345',
            user_type='admin'
        )
        self.student = User.objects.create_user(
            username='rohith',
            email='rohith@blitzcyberlab.io',
            password='Student@12345',
            user_type='student'
        )

        self.instructor = User.objects.create_user(
            username='instructor',
            email='instructor@blitzcyberlab.io',
            password='Instructor@12345',
            user_type='instructor'
        )

    def test_admin_login_with_email_success(self):
        response = self.client.post('/api/auth/login/', {
            'email': 'admin@blitzcyberlab.io',
            'password': 'Admin@12345'
        }, format='json')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertNotIn('token', response.data)
        self.assertIn('csrf_token', response.data)
        self.assertFalse(response.data['user']['has_accepted_policy'])
        self.assertNotIn('admin_url', response.data)
        self.assertIn('sessionid', response.cookies)
        self.assertTrue(response.cookies['sessionid']['httponly'])
        self.assertEqual(response.data['user_type'], 'admin')
        self.assertEqual(response.data['user']['user_type'], 'admin')
        self.assertEqual(response.data['user']['email'], 'admin@blitzcyberlab.io')

        accept_res = self.client.post('/api/auth/accept-policy/', {'accepted': True}, format='json')
        self.assertEqual(accept_res.status_code, status.HTTP_200_OK)
        self.assertTrue(accept_res.data['user']['has_accepted_policy'])
        self.assertIn('admin_url', accept_res.data)

    def test_instructor_login_and_admin_permission_success(self):
        response = self.client.post('/api/auth/login/', {
            'email': 'instructor@blitzcyberlab.io',
            'password': 'Instructor@12345'
        }, format='json')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertNotIn('token', response.data)
        self.assertNotIn('admin_url', response.data)
        self.assertIn('sessionid', response.cookies)
        self.assertEqual(response.data['user_type'], 'instructor')
        self.assertEqual(response.data['user']['user_type'], 'instructor')
        self.assertTrue(response.data['user']['is_admin'])

        # Verify instructor can access admin endpoints (e.g. students list) via session cookie
        admin_res = self.client.get('/api/students/')
        self.assertEqual(admin_res.status_code, status.HTTP_200_OK)

    def test_admin_login_with_username_success(self):
        response = self.client.post('/api/auth/login/', {
            'username': 'admin',
            'password': 'Admin@12345'
        }, format='json')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['user_type'], 'admin')

    def test_student_login_success(self):
        response = self.client.post('/api/auth/login/', {
            'email': 'rohith@blitzcyberlab.io',
            'password': 'Student@12345'
        }, format='json')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertNotIn('admin_url', response.data)
        self.assertEqual(response.data['user_type'], 'student')

    def test_login_invalid_password_returns_uniform_error(self):
        response = self.client.post('/api/auth/login/', {
            'email': 'admin@blitzcyberlab.io',
            'password': 'WrongPassword'
        }, format='json')

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data, {'detail': 'Invalid credentials.'})

    def test_unauthenticated_returns_401(self):
        res = self.client.get('/api/auth/me/')
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_csrf_enforced_for_cookie_authenticated_writes(self):
        csrf_client = APIClient(enforce_csrf_checks=True)
        login_res = csrf_client.post('/api/auth/login/', {
            'email': 'rohith@blitzcyberlab.io',
            'password': 'Student@12345'
        }, format='json')
        self.assertEqual(login_res.status_code, status.HTTP_200_OK)
        csrf_token = login_res.data['csrf_token']

        # Missing CSRF header is rejected
        denied = csrf_client.post('/api/auth/logout/', {}, format='json')
        self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)

        # Valid CSRF header succeeds
        ok = csrf_client.post('/api/auth/logout/', {}, format='json', HTTP_X_CSRFTOKEN=csrf_token)
        self.assertEqual(ok.status_code, status.HTTP_200_OK)

    def test_cors_blocks_arbitrary_origin(self):
        res = self.client.get('/api/auth/me/', HTTP_ORIGIN='https://evil.example')
        self.assertNotIn('Access-Control-Allow-Origin', res)

        allowed = self.client.get('/api/auth/me/', HTTP_ORIGIN='https://decodexe.com')
        self.assertEqual(allowed.get('Access-Control-Allow-Origin'), 'https://decodexe.com')
        self.assertEqual(allowed.get('Access-Control-Allow-Credentials'), 'true')

    def test_old_admin_path_not_exposed_and_rotated_path_protected(self):
        old_res = self.client.get('/asdfg/hjkl/admin/login/')
        self.assertEqual(old_res.status_code, status.HTTP_404_NOT_FOUND)

        rotated_url = '/' + settings.DJANGO_ADMIN_PATH.lstrip('/') + 'login/'
        self.assertEqual(self.client.get(rotated_url).status_code, status.HTTP_200_OK)

        with override_settings(ADMIN_ALLOWED_IPS=['203.0.113.10']):
            blocked = self.client.get(rotated_url, REMOTE_ADDR='198.51.100.5')
            self.assertEqual(blocked.status_code, status.HTTP_403_FORBIDDEN)
            allowed = self.client.get(rotated_url, REMOTE_ADDR='203.0.113.10')
            self.assertEqual(allowed.status_code, status.HTTP_200_OK)

    def test_login_lockout_after_five_failures_preserves_classroom_peers(self):
        for _ in range(5):
            res = self.client.post('/api/auth/login/', {
                'email': 'rohith@blitzcyberlab.io',
                'password': 'WrongPassword'
            }, format='json', REMOTE_ADDR='198.51.100.20')
            self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

        # 6th attempt (even with correct password) is locked out with 429
        locked = self.client.post('/api/auth/login/', {
            'email': 'rohith@blitzcyberlab.io',
            'password': 'Student@12345'
        }, format='json', REMOTE_ADDR='198.51.100.20')
        self.assertEqual(locked.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertIn('Retry-After', locked)
        self.assertTrue(AuditLog.objects.filter(action_type='AUTH_LOGIN', severity='WARNING').exists())

        # Another student sharing the same classroom IP is NOT locked out
        peer = self.client.post('/api/auth/login/', {
            'email': 'instructor@blitzcyberlab.io',
            'password': 'Instructor@12345'
        }, format='json', REMOTE_ADDR='198.51.100.20')
        self.assertEqual(peer.status_code, status.HTTP_200_OK)

    def test_role_access_flags_in_api(self):
        from accounts.serializers import UserSerializer
        admin_data = UserSerializer(self.admin).data
        self.assertTrue(admin_data['can_access_django_admin'])
        self.assertTrue(admin_data['can_access_admin_dashboard'])
        self.assertTrue(admin_data['can_access_student_panel'])

        instructor_data = UserSerializer(self.instructor).data
        self.assertFalse(instructor_data['can_access_django_admin'])
        self.assertTrue(instructor_data['can_access_admin_dashboard'])
        self.assertFalse(instructor_data['can_access_student_panel'])

        student_data = UserSerializer(self.student).data
        self.assertFalse(student_data['can_access_django_admin'])
        self.assertFalse(student_data['can_access_admin_dashboard'])
        self.assertTrue(student_data['can_access_student_panel'])

    def test_django_admin_permission_check(self):
        from django.contrib import admin
        from django.test import RequestFactory
        factory = RequestFactory()

        # Admin user
        req_admin = factory.get('/admin/')
        req_admin.user = self.admin
        self.assertTrue(admin.site.has_permission(req_admin))

        # Instructor user - MUST NOT have Django admin panel access
        req_ins = factory.get('/admin/')
        req_ins.user = self.instructor
        self.assertFalse(admin.site.has_permission(req_ins))

        # Student user - MUST NOT have Django admin panel access
        req_stu = factory.get('/admin/')
        req_stu.user = self.student
        self.assertFalse(admin.site.has_permission(req_stu))

    def test_student_cannot_access_admin_endpoints(self):
        # Authenticate as student via HttpOnly session cookie
        login_res = self.client.post('/api/auth/login/', {
            'email': 'rohith@blitzcyberlab.io',
            'password': 'Student@12345'
        }, format='json')
        self.assertEqual(login_res.status_code, status.HTTP_200_OK)

        # Attempt to access admin dashboard API
        res = self.client.get('/api/students/')
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_instructor_cannot_create_admin_account(self):
        # Authenticate as instructor via HttpOnly session cookie
        login_res = self.client.post('/api/auth/login/', {
            'email': 'instructor@blitzcyberlab.io',
            'password': 'Instructor@12345'
        }, format='json')
        self.assertEqual(login_res.status_code, status.HTTP_200_OK)

        # Attempt to create an admin user
        res = self.client.post('/api/students/', {
            'username': 'newadmin',
            'email': 'newadmin@blitzcyberlab.io',
            'first_name': 'New',
            'password': 'AdminPassword@123',
            'confirm_password': 'AdminPassword@123',
            'user_type': 'admin'
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)



class StudentCreateAndPasswordTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_user(
            username='admin', email='admin@blitzcyberlab.io', password='Admin@12345', user_type='admin'
        )
        self.instructor = User.objects.create_user(
            username='instructor', email='instructor@blitzcyberlab.io', password='Instructor@12345', user_type='instructor'
        )
        self.student = User.objects.create_user(
            username='rohith', email='rohith@blitzcyberlab.io', password='Student@12345', user_type='student'
        )

    def _create(self, **overrides):
        payload = {
            'first_name': 'Anjali', 'last_name': 'S', 'email': 'Anjali@Example.com',
            'password': 'Strong#Pass2026', 'confirm_password': 'Strong#Pass2026',
            'lab_access_mode': 'unrestricted', 'subject_ids': [],
        }
        payload.update(overrides)
        return self.client.post('/api/students/', payload, format='json')

    def test_username_defaults_to_email(self):
        self.client.force_authenticate(self.instructor)
        response = self._create()
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        user = User.objects.get(email='anjali@example.com')
        self.assertEqual(user.username, 'anjali@example.com')
        self.assertEqual(user.user_type, 'student')

        # The student can log in with the email
        login = self.client.post('/api/auth/login/', {'email': 'anjali@example.com', 'password': 'Strong#Pass2026'}, format='json')
        self.assertEqual(login.status_code, status.HTTP_200_OK)

    def test_class_based_requires_class(self):
        self.client.force_authenticate(self.admin)
        response = self._create(lab_access_mode='class_based')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_mismatched_passwords_rejected(self):
        self.client.force_authenticate(self.admin)
        response = self._create(confirm_password='Different#2026')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_instructor_and_admin_can_change_student_password(self):
        for actor, new_password in ((self.instructor, 'NewStudent#2026'), (self.admin, 'Another#Pass2026')):
            self.client.force_authenticate(actor)
            response = self.client.post(f'/api/students/{self.student.id}/set-password/', {
                'password': new_password, 'confirm_password': new_password,
            }, format='json')
            self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
            self.student.refresh_from_db()
            self.assertTrue(self.student.check_password(new_password))

    def test_set_password_validation_and_targets(self):
        self.client.force_authenticate(self.instructor)
        url = f'/api/students/{self.student.id}/set-password/'
        self.assertEqual(self.client.post(url, {'password': 'Abc#12345', 'confirm_password': 'nope'}, format='json').status_code, 400)
        self.assertEqual(self.client.post(url, {'password': '123', 'confirm_password': '123'}, format='json').status_code, 400)
        # Only student accounts can be changed through this endpoint
        admin_url = f'/api/students/{self.admin.id}/set-password/'
        self.assertEqual(self.client.post(admin_url, {'password': 'Strong#Pass2026', 'confirm_password': 'Strong#Pass2026'}, format='json').status_code, 404)

    def test_students_cannot_change_passwords(self):
        self.client.force_authenticate(self.student)
        response = self.client.post(f'/api/students/{self.student.id}/set-password/', {
            'password': 'Strong#Pass2026', 'confirm_password': 'Strong#Pass2026',
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


class AccountStatusTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_user(
            username='admin', email='admin@blitzcyberlab.io', password='Admin@12345', user_type='admin'
        )
        self.instructor = User.objects.create_user(
            username='instructor', email='instructor@blitzcyberlab.io', password='Instructor@12345', user_type='instructor'
        )
        self.student = User.objects.create_user(
            username='rohith', email='rohith@blitzcyberlab.io', password='Student@12345', user_type='student'
        )

    def _set_active(self, user, value):
        return self.client.patch(f'/api/students/{user.id}/', {'is_active': value}, format='json')

    def test_admin_can_deactivate_and_reactivate(self):
        student_client = APIClient()
        self.assertEqual(
            student_client.post('/api/auth/login/', {'email': 'rohith@blitzcyberlab.io', 'password': 'Student@12345'}, format='json').status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(student_client.get('/api/auth/me/').status_code, status.HTTP_200_OK)

        self.client.force_authenticate(self.admin)
        self.assertEqual(self._set_active(self.student, False).status_code, status.HTTP_200_OK)
        self.student.refresh_from_db()
        self.assertFalse(self.student.is_active)
        # Deactivated student's existing session is immediately revoked
        self.assertEqual(student_client.get('/api/auth/me/').status_code, status.HTTP_401_UNAUTHORIZED)

        res = self.client.post('/api/auth/login/', {'email': 'rohith@blitzcyberlab.io', 'password': 'Student@12345'}, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(res.data, {'detail': 'Invalid credentials.'})

        self.assertEqual(self._set_active(self.student, True).status_code, status.HTTP_200_OK)
        self.student.refresh_from_db()
        self.assertTrue(self.student.is_active)

    def test_instructor_cannot_change_status(self):
        self.client.force_authenticate(self.instructor)
        self.assertEqual(self._set_active(self.student, False).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.delete(f'/api/students/{self.student.id}/').status_code, status.HTTP_403_FORBIDDEN)
        self.student.refresh_from_db()
        self.assertTrue(self.student.is_active)

    def test_admin_cannot_deactivate_self(self):
        self.client.force_authenticate(self.admin)
        self.assertEqual(self._set_active(self.admin, False).status_code, status.HTTP_400_BAD_REQUEST)
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)
