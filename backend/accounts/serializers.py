from rest_framework import serializers
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from .models import CURRENT_POLICY_VERSION, User


class UserSerializer(serializers.ModelSerializer):
    is_admin = serializers.BooleanField(read_only=True)
    can_access_django_admin = serializers.BooleanField(read_only=True)
    can_access_admin_dashboard = serializers.BooleanField(read_only=True)
    can_access_student_panel = serializers.BooleanField(read_only=True)
    has_accepted_policy = serializers.BooleanField(source='has_accepted_current_policy', read_only=True)
    current_policy_version = serializers.SerializerMethodField()
    full_name = serializers.SerializerMethodField()
    enrolled_courses = serializers.SerializerMethodField()
    courses_count = serializers.SerializerMethodField()
    enrolled_subjects = serializers.SerializerMethodField()
    subjects_count = serializers.SerializerMethodField()
    assigned_class_id = serializers.IntegerField(source='assigned_class.id', read_only=True, allow_null=True)
    assigned_class_name = serializers.CharField(source='assigned_class.name', read_only=True, allow_null=True)
    assigned_class_code = serializers.CharField(source='assigned_class.code', read_only=True, allow_null=True)
    is_class_restricted = serializers.BooleanField(read_only=True)

    class Meta:
        model = User
        fields = [
            'id',
            'username',
            'email',
            'first_name',
            'last_name',
            'full_name',
            'user_type',
            'is_admin',
            'can_access_django_admin',
            'can_access_admin_dashboard',
            'can_access_student_panel',
            'organization',
            'phone_number',
            'is_active',
            'is_lab_access_blocked',
            'lab_access_block_reason',
            'assigned_class_id',
            'assigned_class_name',
            'assigned_class_code',
            'lab_access_mode',
            'is_class_restricted',
            'date_joined',
            'enrolled_courses',
            'courses_count',
            'enrolled_subjects',
            'subjects_count',
            'has_accepted_policy',
            'accepted_policy_version',
            'accepted_policy_at',
            'current_policy_version',
        ]
        read_only_fields = [
            'id', 'is_admin', 'can_access_django_admin', 'can_access_admin_dashboard',
            'can_access_student_panel', 'full_name', 'date_joined',
            'assigned_class_id', 'assigned_class_name', 'assigned_class_code', 'is_class_restricted',
            'enrolled_courses', 'courses_count',
            'enrolled_subjects', 'subjects_count',
            'has_accepted_policy', 'accepted_policy_version', 'accepted_policy_at', 'current_policy_version',
        ]

    def get_current_policy_version(self, obj):
        return CURRENT_POLICY_VERSION

    def get_full_name(self, obj):
        name = f"{obj.first_name} {obj.last_name}".strip()
        return name or obj.username

    def get_enrolled_courses(self, obj):
        if obj.user_type != 'student':
            return []
        from courses.models import Enrollment
        enrollments = Enrollment.objects.filter(student=obj, is_active=True).select_related('course')
        return [
            {
                'id': e.course.id,
                'enrollment_id': e.id,
                'name': e.course.name,
                'price': float(e.course.price),
                'duration_weeks': e.course.duration_weeks,
                'fee_status': e.fee_status,
                'fee_status_display': e.get_fee_status_display(),
                'is_on_hold': e.is_on_hold,
                'hold_reason': e.hold_reason,
                'enrolled_at': e.enrolled_at,
            }
            for e in enrollments
        ]

    def get_courses_count(self, obj):
        if obj.user_type != 'student':
            return 0
        from courses.models import Enrollment
        return Enrollment.objects.filter(student=obj, is_active=True).count()

    def get_enrolled_subjects(self, obj):
        if obj.user_type != 'student':
            return []
        from courses.models import SubjectEnrollment
        enrollments = SubjectEnrollment.objects.filter(student=obj, is_active=True).select_related('subject', 'subject__course')
        return [
            {
                'id': e.subject.id,
                'enrollment_id': e.id,
                'name': e.subject.name,
                'code': e.subject.code,
                'credits_or_hours': e.subject.credits_or_hours,
                'course_id': e.subject.course_id if e.subject else None,
                'course_name': e.subject.course.name if e.subject and e.subject.course else None,
                'enrolled_at': e.enrolled_at,
                'is_active': e.is_active,
            }
            for e in enrollments
        ]

    def get_subjects_count(self, obj):
        if obj.user_type != 'student':
            return 0
        from courses.models import SubjectEnrollment
        return SubjectEnrollment.objects.filter(student=obj, is_active=True).count()


class CreateStudentSerializer(serializers.ModelSerializer):
    password = serializers.CharField(
        write_only=True,
        required=True,
        style={'input_type': 'password'},
    )
    confirm_password = serializers.CharField(
        write_only=True,
        required=True,
        style={'input_type': 'password'},
    )
    email = serializers.EmailField(required=True)
    # Optional: when omitted the student's email is used as the username
    username = serializers.CharField(required=False, allow_blank=True, max_length=150)
    first_name = serializers.CharField(required=True, max_length=50)
    last_name = serializers.CharField(required=False, allow_blank=True, max_length=50)
    course_ids = serializers.ListField(
        child=serializers.IntegerField(),
        required=False,
        write_only=True,
        default=list
    )
    subject_ids = serializers.ListField(
        child=serializers.IntegerField(),
        required=False,
        write_only=True,
        default=list
    )
    assigned_class_id = serializers.IntegerField(
        required=False,
        allow_null=True,
        write_only=True,
        default=None
    )
    lab_access_mode = serializers.CharField(
        required=False,
        default='unrestricted'
    )

    class Meta:
        model = User
        fields = [
            'username',
            'email',
            'first_name',
            'last_name',
            'phone_number',
            'organization',
            'password',
            'confirm_password',
            'user_type',
            'course_ids',
            'subject_ids',
            'assigned_class_id',
            'lab_access_mode',
        ]

    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError('A user with this email already exists.')
        return value.lower()

    def validate(self, attrs):
        # Username defaults to the email address
        username = (attrs.get('username') or '').strip() or attrs['email']
        if User.objects.filter(username__iexact=username).exists():
            raise serializers.ValidationError({'username': 'This username is already taken.'})
        attrs['username'] = username

        if attrs.get('lab_access_mode') == 'class_based' and not attrs.get('assigned_class_id'):
            raise serializers.ValidationError({'assigned_class_id': 'Select a class for Class-Based lab access.'})

        if attrs['password'] != attrs['confirm_password']:
            raise serializers.ValidationError({'confirm_password': 'Passwords do not match.'})
        try:
            validate_password(attrs['password'])
        except Exception as e:
            raise serializers.ValidationError({'password': list(e.messages)})
        return attrs

    def create(self, validated_data):
        course_ids = validated_data.pop('course_ids', [])
        subject_ids = validated_data.pop('subject_ids', [])
        assigned_class_id = validated_data.pop('assigned_class_id', None)
        lab_access_mode = validated_data.pop('lab_access_mode', 'unrestricted')
        validated_data.pop('confirm_password')
        password = validated_data.pop('password')
        user_type = validated_data.pop('user_type', 'student')
        user = User(**validated_data)
        user.user_type = user_type if user_type in ('student', 'instructor', 'admin') else 'student'

        if assigned_class_id:
            from courses.models import StudentClass
            student_class = StudentClass.objects.filter(id=assigned_class_id, is_active=True).first()
            if student_class:
                user.assigned_class = student_class
                user.lab_access_mode = lab_access_mode or 'class_based'
            else:
                user.lab_access_mode = lab_access_mode or 'unrestricted'
        else:
            user.lab_access_mode = lab_access_mode or 'unrestricted'

        user.set_password(password)
        user.save()

        if subject_ids:
            from courses.models import Subject, SubjectEnrollment
            valid_subjects = Subject.objects.filter(id__in=subject_ids, is_active=True)
            for sub in valid_subjects:
                SubjectEnrollment.objects.get_or_create(
                    student=user,
                    subject=sub,
                    defaults={'is_active': True}
                )

        if course_ids:
            from courses.models import Course, Enrollment
            valid_courses = Course.objects.filter(id__in=course_ids, is_active=True)
            for course in valid_courses:
                Enrollment.objects.get_or_create(
                    student=user,
                    course=course,
                    defaults={'fee_status': 'DUE', 'is_active': True}
                )
        return user


class UpdateStudentSerializer(serializers.ModelSerializer):
    assigned_class_id = serializers.IntegerField(required=False, allow_null=True, write_only=True)

    class Meta:
        model = User
        fields = [
            'first_name', 'last_name', 'email', 'phone_number',
            'organization', 'user_type', 'is_active', 'is_lab_access_blocked',
            'lab_access_block_reason', 'assigned_class_id', 'lab_access_mode'
        ]

    def update(self, instance, validated_data):
        if 'assigned_class_id' in validated_data:
            assigned_class_id = validated_data.pop('assigned_class_id')
            if assigned_class_id:
                from courses.models import StudentClass
                instance.assigned_class = StudentClass.objects.filter(id=assigned_class_id).first()
                if not validated_data.get('lab_access_mode'):
                    instance.lab_access_mode = 'class_based'
            else:
                instance.assigned_class = None
                if not validated_data.get('lab_access_mode'):
                    instance.lab_access_mode = 'unrestricted'
        return super().update(instance, validated_data)


class LoginSerializer(serializers.Serializer):
    email = serializers.CharField(required=False, allow_blank=True)
    username = serializers.CharField(required=False, allow_blank=True)
    password = serializers.CharField(write_only=True, style={'input_type': 'password'})

    def validate(self, attrs):
        email_or_username = (attrs.get('email') or attrs.get('username') or '').strip()
        password = attrs.get('password')

        if not email_or_username or not password:
            raise serializers.ValidationError('Invalid credentials.')

        request = self.context.get('request')
        user = None

        # Check if login with email
        if '@' in email_or_username:
            user_obj = User.objects.filter(email__iexact=email_or_username).first()
            if user_obj:
                user = authenticate(request=request, username=user_obj.username, password=password)

        # If not matched or no '@', authenticate with username directly
        if user is None:
            user = authenticate(request=request, username=email_or_username, password=password)

        if not user or not user.is_active:
            raise serializers.ValidationError('Invalid credentials.')

        return {
            'user': user,
        }


class AuditLogSerializer(serializers.ModelSerializer):
    timestamp_formatted = serializers.SerializerMethodField()
    actor_display = serializers.SerializerMethodField()
    action_type_display = serializers.CharField(source='get_action_type_display', read_only=True)

    class Meta:
        from .models import AuditLog
        model = AuditLog
        fields = [
            'id',
            'actor',
            'actor_username',
            'actor_email',
            'actor_role',
            'actor_display',
            'action_type',
            'action_type_display',
            'severity',
            'target_entity',
            'target_id',
            'target_name',
            'description',
            'details',
            'ip_address',
            'user_agent',
            'timestamp',
            'timestamp_formatted',
        ]

    def get_timestamp_formatted(self, obj):
        return obj.timestamp.strftime('%b %d, %Y • %H:%M:%S')

    def get_actor_display(self, obj):
        if obj.actor:
            name = obj.actor.get_full_name()
            if name:
                return f"{name} (@{obj.actor.username})"
            return f"@{obj.actor.username}"
        return obj.actor_username or 'System'

