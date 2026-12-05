import logging

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated, IsAdminUser
from rest_framework.authtoken.models import Token
from django.contrib.auth import login, logout
from django.contrib.sessions.models import Session
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404
from django.utils import timezone
from .models import CURRENT_POLICY_VERSION, User, AuditLog
from .serializers import (
    LoginSerializer,
    UserSerializer,
    CreateStudentSerializer,
    UpdateStudentSerializer,
    AuditLogSerializer,
)
from .audit import record_audit_log
from django.db.models import Q, Count
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from blitz_backend.pagination import paginate
from blitz_backend.security import (
    clear_login_failures,
    get_django_admin_url,
    is_login_locked,
    record_login_failure,
)
from blitz_backend.throttling import (
    LoginRateThrottle,
    PasswordChangeRateThrottle,
    client_ip,
    with_default_throttles,
)

logger = logging.getLogger(__name__)


def revoke_user_sessions(user):
    """Deletes any legacy DRF tokens and active Django sessions for a user."""
    Token.objects.filter(user=user).delete()
    target_id = str(user.pk)
    for session in Session.objects.filter(expire_date__gte=timezone.now()):
        try:
            if str(session.get_decoded().get('_auth_user_id')) == target_id:
                session.delete()
        except Exception:
            continue


class IsAdminOrStaff(IsAuthenticated):
    """Custom permission: user must be authenticated and have admin, instructor, or staff user_type."""
    def has_permission(self, request, view):
        return (
            super().has_permission(request, view)
            and (
                request.user.is_staff
                or request.user.is_superuser
                or request.user.user_type in ('admin', 'instructor')
            )
        )


class LoginView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    # Brute-force protection: strict per-IP limit on login attempts
    throttle_classes = with_default_throttles(LoginRateThrottle)

    def post(self, request):
        ident = ''
        if isinstance(request.data, dict):
            ident = str(request.data.get('email') or request.data.get('username') or '').strip()

        retry_after = is_login_locked(request, ident)
        if retry_after:
            return Response(
                {'detail': 'Too many failed login attempts. Please try again later.'},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
                headers={'Retry-After': str(retry_after)},
            )

        request._api_login_handled = True
        serializer = LoginSerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            user = serializer.validated_data['user']
            clear_login_failures(request, ident)
            if ident.lower() != user.username.lower():
                clear_login_failures(request, user.username)

            login(request, user)
            csrf_token = get_token(request)
            user_data = UserSerializer(user).data

            record_audit_log(
                action_type='AUTH_LOGIN',
                description=f"User '{user.username}' logged in.",
                request=request,
                actor=user,
                target_entity='User',
                target_id=user.id,
                target_name=user.username,
                severity='INFO'
            )

            payload = {
                'user': user_data,
                'user_type': user_data['user_type'],
                'csrf_token': csrf_token,
                'message': 'Login successful',
            }
            if user.can_access_django_admin and user.has_accepted_current_policy:
                payload['admin_url'] = get_django_admin_url(request)

            return Response(payload, status=status.HTTP_200_OK)

        record_login_failure(request, ident)
        logger.info('Failed API login attempt from ip=%s', client_ip(request))
        return Response({'detail': 'Invalid credentials.'}, status=status.HTTP_400_BAD_REQUEST)


class CurrentUserView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        serializer = UserSerializer(request.user)
        payload = {
            'user': serializer.data,
            'user_type': serializer.data['user_type'],
            'csrf_token': get_token(request),
        }
        if request.user.can_access_django_admin and request.user.has_accepted_current_policy:
            payload['admin_url'] = get_django_admin_url(request)
        return Response(payload, status=status.HTTP_200_OK)


class AcceptPolicyView(APIView):
    """
    POST /api/auth/accept-policy/
    Records explicit acceptance of the Cyber E-Lab User Agreement & Acceptable Use Policy.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        if request.data.get('accepted') is not True:
            return Response(
                {'detail': 'You must select "I Agree" to accept the User Agreement & Acceptable Use Policy.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = request.user
        user.accepted_policy_version = CURRENT_POLICY_VERSION
        user.accepted_policy_at = timezone.now()
        user.save(update_fields=['accepted_policy_version', 'accepted_policy_at'])

        record_audit_log(
            action_type='POLICY_ACCEPT',
            description=f"User '{user.username}' accepted Cyber E-Lab User Agreement ({CURRENT_POLICY_VERSION}).",
            request=request,
            actor=user,
            target_entity='User',
            target_id=user.id,
            target_name=user.username,
            severity='INFO',
            details={'policy_version': CURRENT_POLICY_VERSION},
        )

        user_data = UserSerializer(user).data
        payload = {
            'user': user_data,
            'user_type': user_data['user_type'],
            'csrf_token': get_token(request),
            'message': 'User Agreement accepted.',
        }
        if user.can_access_django_admin:
            payload['admin_url'] = get_django_admin_url(request)
        return Response(payload, status=status.HTTP_200_OK)


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user = request.user
        record_audit_log(
            action_type='AUTH_LOGOUT',
            description=f"User '{user.username}' logged out.",
            request=request,
            actor=user,
            target_entity='User',
            target_id=user.id,
            target_name=user.username,
            severity='INFO'
        )

        Token.objects.filter(user=user).delete()
        logout(request)

        return Response({'message': 'Logged out successfully'}, status=status.HTTP_200_OK)



def class_assignment_denied(request, current_class_id=None):
    """
    Moving a student into or out of a class counts as managing that class:
    instructors may only do it for classes they created or were given access to.
    """
    if 'assigned_class_id' not in request.data:
        return None
    from courses.models import StudentClass  # local import: courses.views imports this module
    new_id = request.data.get('assigned_class_id') or None
    try:
        new_id = int(new_id) if new_id is not None else None
    except (TypeError, ValueError):
        return None  # the serializer reports the invalid value
    if new_id == current_class_id:
        return None
    for class_id in {new_id, current_class_id} - {None}:
        class_obj = StudentClass.objects.filter(pk=class_id).first()
        if class_obj and not class_obj.can_manage(request.user):
            return Response({
                'detail': f"You can't move students into or out of class '{class_obj.name}' — you don't manage it."
            }, status=status.HTTP_403_FORBIDDEN)
    return None


class StudentListCreateView(APIView):
    """
    GET  /api/students/      - List all students (admin only)
    POST /api/students/      - Create a new student (admin only)
    """
    permission_classes = [IsAdminOrStaff]

    def get(self, request):
        search = request.query_params.get('search', '').strip()
        user_type_filter = request.query_params.get('user_type') or request.query_params.get('role')
        students = User.objects.filter(user_type__in=['student', 'instructor', 'admin'])
        students = students.select_related('assigned_class').order_by('date_joined', 'id')

        class_id = request.query_params.get('class_id') or request.query_params.get('assigned_class')
        if class_id:
            if class_id in ('unassigned', 'none'):
                students = students.filter(assigned_class__isnull=True)
            else:
                students = students.filter(assigned_class_id=class_id)

        access_mode = request.query_params.get('lab_access_mode')
        if access_mode:
            students = students.filter(lab_access_mode=access_mode)

        if search:
            from django.db.models import Q
            students = students.filter(
                Q(first_name__icontains=search) |
                Q(last_name__icontains=search) |
                Q(email__icontains=search) |
                Q(username__icontains=search)
            )

        # Per-role totals for the filter tabs (all other filters applied, role filter not)
        role_counts = {'student': 0, 'instructor': 0, 'admin': 0}
        for row in students.order_by().values('user_type').annotate(n=Count('id')):
            role_counts[row['user_type']] = row['n']

        if user_type_filter:
            students = students.filter(user_type=user_type_filter)

        page_items, meta = paginate(request, students)
        serializer = UserSerializer(page_items, many=True)
        return Response({
            **meta,
            'role_counts': role_counts,
            'results': serializer.data,
        }, status=status.HTTP_200_OK)

    def post(self, request):
        target_role = request.data.get('user_type', 'student')
        is_platform_admin = bool(getattr(request.user, 'user_type', None) == 'admin' or getattr(request.user, 'is_superuser', False))
        is_instructor = bool(getattr(request.user, 'user_type', None) == 'instructor')

        if is_instructor and target_role != 'student':
            return Response({
                'detail': 'Instructors are only authorized to create Student accounts.'
            }, status=status.HTTP_403_FORBIDDEN)

        if target_role == 'admin' and not is_platform_admin:
            return Response({
                'detail': 'Only Platform Administrators can create Admin accounts.'
            }, status=status.HTTP_403_FORBIDDEN)

        denied = class_assignment_denied(request)
        if denied:
            return denied

        serializer = CreateStudentSerializer(data=request.data)
        if serializer.is_valid():
            student = serializer.save()
            name = student.get_full_name() or student.username

            record_audit_log(
                action_type='USER_CREATE',
                description=f"Created {student.user_type} account '{name}' (@{student.username}).",
                request=request,
                actor=request.user,
                target_entity='User',
                target_id=student.id,
                target_name=name,
                severity='NOTICE',
                details={'username': student.username, 'email': student.email, 'user_type': student.user_type}
            )

            return Response({
                'message': f'{student.get_user_type_display()} "{name}" created successfully.',
                'student': UserSerializer(student).data,
            }, status=status.HTTP_201_CREATED)

        # Flatten first error for UI display
        errors = serializer.errors
        first_field = next(iter(errors))
        first_msg = errors[first_field]
        if isinstance(first_msg, list):
            first_msg = first_msg[0]
        if isinstance(first_msg, dict):
            sub_field = next(iter(first_msg))
            first_msg = first_msg[sub_field]
            if isinstance(first_msg, list):
                first_msg = first_msg[0]

        return Response({
            'detail': str(first_msg),
            'errors': errors,
        }, status=status.HTTP_400_BAD_REQUEST)


class StudentSetPasswordView(APIView):
    """
    POST /api/students/<id>/set-password/  - Admin or instructor sets a new password for a student.
    Body: { password, confirm_password }. Existing sessions of the student are signed out.
    """
    permission_classes = [IsAdminOrStaff]
    # Credential changes get a strict per-user limit
    throttle_classes = with_default_throttles(PasswordChangeRateThrottle)

    def post(self, request, pk):
        student = get_object_or_404(User, pk=pk, user_type='student')
        password = request.data.get('password') or ''
        confirm = request.data.get('confirm_password') or ''

        if not password:
            return Response({'detail': 'Password is required.'}, status=status.HTTP_400_BAD_REQUEST)
        if password != confirm:
            return Response({'detail': 'Passwords do not match.'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            validate_password(password, user=student)
        except DjangoValidationError as e:
            return Response({'detail': ' '.join(e.messages)}, status=status.HTTP_400_BAD_REQUEST)

        student.set_password(password)
        student.save(update_fields=['password'])
        # Sign the student out everywhere so the old password's sessions stop working
        revoke_user_sessions(student)

        name = student.get_full_name() or student.username
        record_audit_log(
            action_type='USER_UPDATE',
            description=f"Changed password for student '{name}' (@{student.username}).",
            request=request,
            actor=request.user,
            target_entity='User',
            target_id=student.id,
            target_name=name,
            severity='WARNING',
            details={'password_changed': True},
        )
        return Response({'message': f'Password updated for {name}.'}, status=status.HTTP_200_OK)


class StudentDetailView(APIView):
    """
    GET    /api/students/<id>/  - Get a single student
    PATCH  /api/students/<id>/  - Update a student
    DELETE /api/students/<id>/  - Delete (deactivate) a student
    """
    permission_classes = [IsAdminOrStaff]

    def get_student(self, pk):
        return get_object_or_404(User, pk=pk, user_type__in=['student', 'instructor', 'admin'])

    def get(self, request, pk):
        student = self.get_student(pk)
        return Response(UserSerializer(student).data)

    def patch(self, request, pk):
        student = self.get_student(pk)
        is_instructor = bool(getattr(request.user, 'user_type', None) == 'instructor')
        if is_instructor and 'user_type' in request.data and request.data['user_type'] != student.user_type:
            return Response({
                'detail': 'Instructors are not authorized to modify user roles.'
            }, status=status.HTTP_403_FORBIDDEN)

        denied = class_assignment_denied(request, student.assigned_class_id)
        if denied:
            return denied

        was_blocked = student.is_lab_access_blocked
        was_active = student.is_active
        if 'is_active' in request.data:
            denied = self.status_change_denied(request, student)
            if denied:
                return denied

        serializer = UpdateStudentSerializer(student, data=request.data, partial=True)
        if serializer.is_valid():
            updated = serializer.save()
            name = updated.get_full_name() or updated.username

            if 'is_active' in request.data and was_active != updated.is_active:
                if not updated.is_active:
                    # Sign the user out everywhere; SessionAuthentication also rejects inactive users
                    revoke_user_sessions(updated)
                record_audit_log(
                    action_type='USER_UPDATE' if updated.is_active else 'USER_DELETE',
                    description=(
                        f"Reactivated account '{name}' (@{updated.username})." if updated.is_active
                        else f"Deactivated account '{name}' (@{updated.username})."
                    ),
                    request=request,
                    actor=request.user,
                    target_entity='User',
                    target_id=updated.id,
                    target_name=name,
                    severity='NOTICE' if updated.is_active else 'WARNING',
                    details={'is_active': updated.is_active},
                )
            elif 'is_lab_access_blocked' in request.data and was_blocked != updated.is_lab_access_blocked:
                if updated.is_lab_access_blocked:
                    reason_msg = f" Reason: '{updated.lab_access_block_reason}'." if updated.lab_access_block_reason else ""
                    record_audit_log(
                        action_type='LAB_ACCESS_BLOCK',
                        description=f"Blocked practical lab access for student '{name}' (@{updated.username}).{reason_msg}",
                        request=request,
                        actor=request.user,
                        target_entity='User',
                        target_id=updated.id,
                        target_name=name,
                        severity='WARNING',
                        details={'reason': updated.lab_access_block_reason, 'blocked': True}
                    )
                else:
                    record_audit_log(
                        action_type='LAB_ACCESS_UNBLOCK',
                        description=f"Restored practical lab access for student '{name}' (@{updated.username}).",
                        request=request,
                        actor=request.user,
                        target_entity='User',
                        target_id=updated.id,
                        target_name=name,
                        severity='NOTICE',
                        details={'blocked': False}
                    )
            else:
                record_audit_log(
                    action_type='USER_UPDATE',
                    description=f"Updated profile details for '{name}' (@{updated.username}).",
                    request=request,
                    actor=request.user,
                    target_entity='User',
                    target_id=updated.id,
                    target_name=name,
                    severity='INFO',
                    details={'fields_changed': list(request.data.keys())}
                )

            return Response({
                'message': 'Student updated successfully.',
                'student': UserSerializer(student).data,
            })
        return Response({
            'detail': 'Failed to update student.',
            'errors': serializer.errors,
        }, status=status.HTTP_400_BAD_REQUEST)

    @staticmethod
    def status_change_denied(request, target):
        """Only platform admins may activate/deactivate accounts, and never their own."""
        actor = request.user
        if not (getattr(actor, 'user_type', None) == 'admin' or actor.is_superuser):
            return Response({'detail': 'Only platform administrators can change account status.'},
                            status=status.HTTP_403_FORBIDDEN)
        if target.pk == actor.pk:
            return Response({'detail': 'You cannot change the status of your own account.'},
                            status=status.HTTP_400_BAD_REQUEST)
        return None

    def delete(self, request, pk):
        student = self.get_student(pk)
        denied = self.status_change_denied(request, student)
        if denied:
            return denied
        name = student.get_full_name() or student.username
        # Soft delete: deactivate instead of hard-deleting
        student.is_active = False
        student.save()
        revoke_user_sessions(student)

        record_audit_log(
            action_type='USER_DELETE',
            description=f"Deactivated student account '{name}' (@{student.username}).",
            request=request,
            actor=request.user,
            target_entity='User',
            target_id=student.id,
            target_name=name,
            severity='WARNING',
            details={'username': student.username, 'email': student.email}
        )

        return Response({
            'message': f'Student "{name}" has been deactivated.'
        }, status=status.HTTP_200_OK)


class AuditLogListView(APIView):
    """
    GET /api/audit-logs/ - Query immutable audit logs (Admin only)
    Query params:
      - q: search term across actor, description, target_name
      - action: filter by action_type (e.g. USER_CREATE, LAB_CREATE)
      - severity: filter by severity (INFO, NOTICE, WARNING, DANGER)
      - entity: filter by target_entity (User, Lab, Course, Subject, StudyMaterial)
    """
    permission_classes = [IsAdminOrStaff]

    def get(self, request):
        qs = AuditLog.objects.select_related('actor').all()

        q = request.query_params.get('q', '').strip()
        if q:
            qs = qs.filter(
                Q(actor_username__icontains=q) |
                Q(description__icontains=q) |
                Q(target_name__icontains=q) |
                Q(ip_address__icontains=q)
            )

        action = request.query_params.get('action', '').strip()
        if action and action != 'ALL':
            qs = qs.filter(action_type=action)

        severity = request.query_params.get('severity', '').strip()
        if severity and severity != 'ALL':
            qs = qs.filter(severity=severity)

        entity = request.query_params.get('entity', '').strip()
        if entity and entity != 'ALL':
            qs = qs.filter(target_entity=entity)

        # Summary statistics for stats cards
        all_logs = AuditLog.objects.all()
        info_count = all_logs.filter(severity='INFO').count()
        notice_count = all_logs.filter(severity='NOTICE').count()
        warning_count = all_logs.filter(severity='WARNING').count()
        danger_count = all_logs.filter(severity='DANGER').count()

        if 'page' in request.query_params:
            logs, meta = paginate(request, qs)
        else:
            # Unpaginated callers keep the old capped slice for fast loading
            limit = min(int(request.query_params.get('limit', 200)), 500)
            logs, meta = qs[:limit], {'count': qs.count()}

        serializer = AuditLogSerializer(logs, many=True)
        return Response({
            **meta,
            'stats': {
                'total': all_logs.count(),
                'info': info_count,
                'notice': notice_count,
                'warning': warning_count,
                'danger': danger_count,
            },
            'results': serializer.data,
        })

