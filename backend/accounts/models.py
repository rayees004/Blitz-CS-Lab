from django.contrib.auth.models import AbstractUser
from django.db import models

CURRENT_POLICY_VERSION = '2026-12-05'


class User(AbstractUser):
    USER_TYPE_CHOICES = (
        ('admin', 'Admin'),
        ('student', 'Student'),
        ('instructor', 'Instructor'),
    )

    user_type = models.CharField(
        max_length=20,
        choices=USER_TYPE_CHOICES,
        default='student',
        help_text='Role/Type of user in the platform'
    )
    phone_number = models.CharField(max_length=20, blank=True, null=True)
    organization = models.CharField(max_length=150, blank=True, default='Blitz Cyber Lab')
    is_lab_access_blocked = models.BooleanField(
        default=False,
        help_text='If True, student cannot attend, start, or submit practical labs'
    )
    lab_access_block_reason = models.CharField(
        max_length=255,
        blank=True,
        default='',
        help_text='Administrative reason explaining why lab access is blocked'
    )
    assigned_class = models.ForeignKey(
        'courses.StudentClass',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='students',
        help_text='Assigned class for class-based lab access and organization'
    )
    lab_access_mode = models.CharField(
        max_length=20,
        choices=(
            ('unrestricted', 'Unrestricted Access'),
            ('class_based', 'Class-Based Access'),
        ),
        default='unrestricted',
        help_text='Access mode: class_based restricts labs to assigned class; unrestricted gives access to all labs'
    )
    accepted_policy_version = models.CharField(
        max_length=32,
        blank=True,
        default='',
        help_text='Version of the User Agreement & Acceptable Use Policy accepted by the user'
    )
    accepted_policy_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text='UTC timestamp when the user accepted the current policy'
    )

    def save(self, *args, **kwargs):
        # Superusers are platform administrators
        if self.is_superuser:
            self.user_type = 'admin'
            self.is_staff = True
        elif self.user_type == 'admin':
            # Platform admins have Django admin panel access (is_staff = True)
            self.is_staff = True
        elif self.user_type in ('instructor', 'student'):
            # Instructors and Students NEVER have Django admin panel access
            self.is_staff = False

        super().save(*args, **kwargs)

    @property
    def is_admin(self):
        """Returns True if the user has administrative privileges (admin or instructor) for the dashboard."""
        return self.user_type in ('admin', 'instructor') or self.is_superuser or self.is_staff

    @property
    def is_platform_admin(self):
        """Returns True ONLY for platform admins who have Django admin access."""
        return self.user_type == 'admin' or self.is_superuser

    @property
    def is_instructor(self):
        return self.user_type == 'instructor'

    @property
    def is_student(self):
        return self.user_type == 'student'

    @property
    def is_class_restricted(self):
        return bool(self.user_type == 'student' and self.lab_access_mode == 'class_based' and self.assigned_class_id)

    @property
    def can_access_django_admin(self):
        """Django admin panel is accessible ONLY to admins (and superusers)."""
        return bool(self.is_active and (self.user_type == 'admin' or self.is_superuser))

    @property
    def can_access_admin_dashboard(self):
        """Admin dashboard is accessible to instructors and admins."""
        return bool(self.is_active and (self.user_type in ('admin', 'instructor') or self.is_superuser))

    @property
    def can_access_student_panel(self):
        """Student panel is accessible to students and admins."""
        return bool(self.is_active and (self.user_type in ('student', 'admin') or self.is_superuser))

    @property
    def has_accepted_current_policy(self):
        return bool(
            self.accepted_policy_version == CURRENT_POLICY_VERSION
            and self.accepted_policy_at is not None
        )

    def __str__(self):
        return f"{self.username} ({self.user_type})"



class AuditLog(models.Model):
    """
    Immutable audit trail recording administrative and critical system actions.
    """
    ACTION_TYPES = (
        ('USER_CREATE', 'User Created'),
        ('USER_UPDATE', 'User Updated'),
        ('USER_DELETE', 'User Deactivated'),
        ('LAB_ACCESS_BLOCK', 'Lab Access Blocked'),
        ('LAB_ACCESS_UNBLOCK', 'Lab Access Unblocked'),
        ('AUTH_LOGIN', 'User Logged In'),
        ('AUTH_LOGOUT', 'User Logged Out'),
        ('POLICY_ACCEPT', 'User Agreement Accepted'),
        ('COURSE_CREATE', 'Course Created'),
        ('COURSE_UPDATE', 'Course Updated'),
        ('COURSE_DELETE', 'Course Deactivated'),
        ('SUBJECT_CREATE', 'Subject Created'),
        ('SUBJECT_UPDATE', 'Subject Updated'),
        ('SUBJECT_DELETE', 'Subject Deactivated'),
        ('LAB_CREATE', 'Lab Created'),
        ('LAB_UPDATE', 'Lab Updated'),
        ('LAB_DELETE', 'Lab Archived'),
        ('MATERIAL_UPLOAD', 'Material Uploaded'),
        ('MATERIAL_UPDATE', 'Material Updated'),
        ('MATERIAL_DELETE', 'Material Deleted'),
        ('ENROLLMENT_ASSIGN', 'Course Assigned'),
        ('SUBJECT_ASSIGN', 'Subject Assigned'),
        ('SETTINGS_UPDATE', 'Settings Updated'),
        ('OTHER', 'Other Action'),
    )

    SEVERITY_LEVELS = (
        ('INFO', 'Info'),
        ('NOTICE', 'Notice'),
        ('WARNING', 'Warning'),
        ('DANGER', 'Danger'),
    )

    actor = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='audit_actions',
        help_text='Admin or user who performed the action'
    )
    actor_username = models.CharField(max_length=150, blank=True, default='')
    actor_email = models.CharField(max_length=254, blank=True, default='')
    actor_role = models.CharField(max_length=50, blank=True, default='')
    
    action_type = models.CharField(max_length=50, choices=ACTION_TYPES, default='OTHER')
    severity = models.CharField(max_length=20, choices=SEVERITY_LEVELS, default='INFO')
    
    target_entity = models.CharField(max_length=100, blank=True, default='', help_text='Entity type, e.g. User, Lab, Course, Subject, StudyMaterial')
    target_id = models.CharField(max_length=100, blank=True, default='', help_text='ID or primary key of the modified object')
    target_name = models.CharField(max_length=255, blank=True, default='', help_text='Human readable target descriptor')
    
    description = models.TextField(blank=True, default='')
    details = models.JSONField(blank=True, default=dict)
    
    ip_address = models.GenericIPAddressField(blank=True, null=True)
    user_agent = models.CharField(max_length=500, blank=True, default='')
    
    timestamp = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-timestamp']
        verbose_name = 'Audit Log'
        verbose_name_plural = 'Audit Logs'

    def __str__(self):
        return f"[{self.timestamp.strftime('%Y-%m-%d %H:%M:%S')}] {self.actor_username or 'System'}: {self.action_type} ({self.target_name})"

