"""Explicit user DTOs; internal notes and claimant contacts never enter public DTOs."""

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django_otp.plugins.otp_totp.models import TOTPDevice
from drf_spectacular.utils import extend_schema, extend_schema_field, inline_serializer
from rest_framework import serializers, permissions, generics, viewsets, mixins
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from . import services
from .models import (
    Report,
    Case,
    CopyrightComplaint,
    ContentRestriction,
    AccountEnforcement,
    Appeal,
    AuditEvent,
)
from .policy import require_capability
from apps.catalog.models import Track
from apps.accounts.authentication import Authentication
from apps.accounts.sessions import valid_session
from apps.accounts.throttles import AccountOperationThrottle, StaffMFAThrottle


class PrivateResponse:
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "moderation"

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response["Cache-Control"] = "private, no-store"
        return response


def mfa_key(request, *, user=None):
    if not request.auth or not request.auth.get("sid"):
        raise PermissionDenied("A live JWT session is required")
    user = user if user is not None else request.user
    return f"staff-mfa:{user.pk}:{request.auth['sid']}:{user.token_version}"


class StaffMFAVerificationRequired(PermissionDenied):
    default_detail = "Staff MFA verification required"
    default_code = "staff_mfa_required"


class StaffPermission(permissions.BasePermission):
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        services.authorize(request.user, getattr(view, "staff_permission", "review_cases"))
        if not cache.get(mfa_key(request)):
            raise StaffMFAVerificationRequired()
        return True


class MFAInput(serializers.Serializer):
    password = serializers.CharField(write_only=True, max_length=128)
    token = serializers.CharField(max_length=12, required=False, write_only=True)
    device = serializers.CharField(max_length=100, required=False)


class StaffMFA(PrivateResponse, generics.GenericAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = MFAInput
    throttle_classes = [StaffMFAThrottle]

    @extend_schema(
        responses=inline_serializer(
            name="StaffMFAResult",
            fields={
                "detail": serializers.CharField(),
                "device": serializers.CharField(required=False),
                "expires_in": serializers.IntegerField(min_value=1, max_value=600),
                "capabilities": serializers.ListField(child=serializers.CharField()),
            },
        )
    )
    @transaction.atomic
    def post(self, request):
        data = self.get_serializer(data=request.data)
        data.is_valid(raise_exception=True)
        data = data.validated_data
        if not request.user.is_staff or not request.user.check_password(data["password"]):
            services.audit(request.user, "mfa.authentication_failed", request.user, request=request)
            return Response(
                {
                    "error": {
                        "code": "permission_denied",
                        "message": "Staff authentication failed",
                        "details": {},
                    }
                },
                status=403,
            )
        key = mfa_key(request)
        get_user_model().objects.select_for_update().get(pk=request.user.pk)
        if not data.get("token"):
            raise PermissionDenied(
                "Offline staff enrollment is required; this API only verifies existing devices"
            )
        import re

        if not re.fullmatch(r"otp_totp.totpdevice/[0-9]+", data.get("device", "")):
            raise ValidationError("Invalid OTP device identifier")
        device = get_object_or_404(
            TOTPDevice.objects.select_for_update(),
            user=request.user,
            pk=str(data.get("device", "")).split("/")[-1],
        )
        if not device.verify_token(data["token"]):
            services.audit(request.user, "mfa.failed", device, request=request)
            return Response(
                {
                    "error": {
                        "code": "permission_denied",
                        "message": "Staff authentication failed",
                        "details": {},
                    }
                },
                status=403,
            )
        device.refresh_from_db()
        device.confirmed = True
        device.save()
        expires_in = settings.NOCTA_STAFF_MFA_SECONDS
        cache.set(key, True, expires_in)
        services.audit(request.user, "mfa.verified", device, request=request)
        capabilities = [
            permission
            for permission in (
                "review_cases",
                "enforce_content",
                "enforce_accounts",
                "review_copyright",
                "review_appeals",
                "read_audit",
            )
            if request.user.has_perm(f"moderation.{permission}")
        ]
        return Response(
            {
                "detail": "Staff verification complete",
                "expires_in": expires_in,
                "capabilities": capabilities,
            }
        )


class CaseReportSerializer(serializers.ModelSerializer):
    class Meta:
        model = Report
        fields = ["id", "reason", "details", "status", "created_at"]
        read_only_fields = fields


class CaseSerializer(serializers.ModelSerializer):
    reports = CaseReportSerializer(source="report_set", many=True, read_only=True)

    class Meta:
        model = Case
        fields = [
            "id",
            "track",
            "playlist",
            "account",
            "comment",
            "repost",
            "category",
            "state",
            "assignee",
            "revision",
            "resolution",
            "reports",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class CaseActionSerializer(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    kind = serializers.CharField(read_only=True)
    created_at = serializers.DateTimeField(read_only=True)
    expires_at = serializers.DateTimeField(read_only=True, allow_null=True)
    ended_at = serializers.DateTimeField(read_only=True, allow_null=True)
    active = serializers.SerializerMethodField()

    @staticmethod
    def get_active(action) -> bool:
        return action.ended_at is None and (
            action.expires_at is None or action.expires_at > timezone.now()
        )


class CaseDetailSerializer(CaseSerializer):
    account_actions = CaseActionSerializer(source="accountenforcement_set", many=True)
    content_actions = CaseActionSerializer(source="contentrestriction_set", many=True)

    class Meta(CaseSerializer.Meta):
        fields = [*CaseSerializer.Meta.fields, "account_actions", "content_actions"]
        read_only_fields = fields


class CaseChange(serializers.Serializer):
    revision = serializers.IntegerField(min_value=0)
    state = serializers.ChoiceField(
        choices=["investigating", "escalated", "resolved", "dismissed"], required=False
    )
    assignee = serializers.PrimaryKeyRelatedField(
        queryset=get_user_model().objects.all(), required=False, allow_null=True
    )
    note = serializers.CharField(max_length=10000, required=False)
    evidence_references = serializers.ListField(
        child=serializers.URLField(max_length=1000), max_length=10, required=False
    )


class EnforcementInput(serializers.Serializer):
    revision = serializers.IntegerField(min_value=0)
    scope = serializers.ChoiceField(choices=["account", "content"])
    kind = serializers.ChoiceField(
        choices=[
            "hide",
            "quarantine",
            "comments",
            "warning",
            "suspend",
            "upload",
            "publish",
            "comment",
            "interaction",
        ]
    )
    reason = serializers.CharField(max_length=10000)
    expires_at = serializers.DateTimeField(required=False, allow_null=True)
    confirm = serializers.BooleanField()


class RestoreInput(serializers.Serializer):
    revision = serializers.IntegerField(min_value=0)
    scope = serializers.ChoiceField(choices=["account", "content"])
    action = serializers.UUIDField()
    confirm = serializers.BooleanField()
    reason = serializers.CharField(max_length=10000)


class EnforcementResult(serializers.Serializer):
    id = serializers.UUIDField()


def validated(view, request):
    serializer = view.get_serializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


class CaseViewSet(
    PrivateResponse, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet
):
    permission_classes = [StaffPermission]
    serializer_class = CaseSerializer
    queryset = Case.objects.prefetch_related("report_set").order_by("created_at", "id")
    filter_backends = []

    def get_serializer_class(self):
        if self.action == "retrieve":
            return CaseDetailSerializer
        return super().get_serializer_class()

    @extend_schema(responses=CaseSerializer)
    @action(detail=True, methods=["post"], serializer_class=CaseChange)
    def transition(self, request, pk=None):
        obj = services.transition(request.user, pk, validated(self, request), request)
        return Response(CaseSerializer(obj).data)

    @extend_schema(responses={201: EnforcementResult})
    @action(detail=True, methods=["post"], serializer_class=EnforcementInput)
    def enforce(self, request, pk=None):
        obj = services.enforce(request.user, pk, validated(self, request), request)
        return Response({"id": obj.pk}, status=201)

    @extend_schema(responses=EnforcementResult)
    @action(detail=True, methods=["post"], serializer_class=RestoreInput)
    def restore(self, request, pk=None):
        obj = services.restore(request.user, pk, validated(self, request), request)
        return Response({"id": obj.pk})


class CopyrightInput(serializers.Serializer):
    track = serializers.PrimaryKeyRelatedField(queryset=Track.objects.all())
    key = serializers.CharField(max_length=100)
    contact_email = serializers.EmailField()
    claimant_name = serializers.CharField(max_length=200)
    rights_holder = serializers.CharField(max_length=200)
    work = serializers.CharField(max_length=4000)
    description = serializers.CharField(max_length=10000)
    signature = serializers.CharField(max_length=200)
    declarations = serializers.DictField(child=serializers.BooleanField())
    evidence_references = serializers.ListField(
        child=serializers.URLField(max_length=1000), max_length=10, default=list
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in {
            "contact_email",
            "claimant_name",
            "rights_holder",
            "work",
            "description",
            "signature",
        }:
            self.fields[field].required = field in settings.NOCTA_COPYRIGHT_REQUIRED_FIELDS

    def validate_track(self, value):
        from apps.catalog.policy import tracks_for

        if not tracks_for(self.context["request"].user).filter(pk=value.pk).exists():
            raise ValidationError("Target unavailable")
        return value

    def validate_declarations(self, value):
        required = set(settings.NOCTA_COPYRIGHT_DECLARATIONS)
        if set(value) != required or not all(value.values()):
            raise ValidationError("All configured declarations must be acknowledged")
        return value


class CopyrightStatus(serializers.ModelSerializer):
    class Meta:
        model = CopyrightComplaint
        fields = ["id", "state", "created_at"]
        read_only_fields = fields


class CopyrightStaff(serializers.ModelSerializer):
    revision = serializers.IntegerField(source="case.revision", read_only=True)
    track = serializers.UUIDField(source="case.track_id", read_only=True)

    class Meta:
        model = CopyrightComplaint
        fields = [
            "id",
            "claimant",
            "case",
            "revision",
            "track",
            "contact_email",
            "claimant_name",
            "rights_holder",
            "work",
            "description",
            "signature",
            "declarations",
            "evidence_references",
            "state",
            "created_at",
        ]
        read_only_fields = fields


class CopyrightChange(serializers.Serializer):
    revision = serializers.IntegerField(min_value=0)
    state = serializers.ChoiceField(
        choices=["review", "information", "accepted", "rejected", "resolved"]
    )
    note = serializers.CharField(max_length=10000)


class CopyrightViewSet(
    PrivateResponse, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet
):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = CopyrightStatus

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return CopyrightComplaint.objects.none()
        return CopyrightComplaint.objects.filter(claimant=self.request.user).order_by(
            "-created_at", "id"
        )

    @extend_schema(request=CopyrightInput, responses={201: CopyrightStatus})
    def create(self, request):
        require_capability(request.user, "interaction")
        serializer = CopyrightInput(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        obj = services.submit_copyright(request.user, serializer.validated_data, request)
        return Response(CopyrightStatus(obj).data, status=201)


class CopyrightReviewViewSet(
    PrivateResponse, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet
):
    permission_classes = [StaffPermission]
    staff_permission = "review_copyright"
    serializer_class = CopyrightStaff
    queryset = CopyrightComplaint.objects.select_related("case").order_by("created_at", "id")

    @extend_schema(responses=CopyrightStaff)
    @action(detail=True, methods=["post"], serializer_class=CopyrightChange)
    def decide(self, request, pk=None):
        obj = services.decide_copyright(request.user, pk, validated(self, request), request)
        return Response(CopyrightStaff(obj).data)


class AppealInput(serializers.Serializer):
    account_action = serializers.PrimaryKeyRelatedField(
        queryset=AccountEnforcement.objects.all(), required=False
    )
    content_action = serializers.PrimaryKeyRelatedField(
        queryset=ContentRestriction.objects.all(), required=False
    )
    reason = serializers.CharField(max_length=10000)

    def validate(self, data):
        if len(set(data) & {"account_action", "content_action"}) != 1:
            raise ValidationError("Choose exactly one action")
        return data


class AppealStatus(serializers.ModelSerializer):
    class Meta:
        model = Appeal
        fields = ["id", "account_action", "content_action", "state", "created_at"]
        read_only_fields = fields


class StaffAppealDetail(AppealStatus):
    case = serializers.SerializerMethodField()
    action = serializers.SerializerMethodField()

    class Meta(AppealStatus.Meta):
        fields = [*AppealStatus.Meta.fields, "case", "action", "reason"]
        read_only_fields = fields

    @staticmethod
    def _action(appeal):
        return appeal.account_action or appeal.content_action

    @extend_schema_field(
        inline_serializer(
            name="StaffAppealCase",
            fields={
                "id": serializers.UUIDField(),
                "revision": serializers.IntegerField(),
                "category": serializers.CharField(),
            },
        )
    )
    def get_case(self, appeal):
        case = self._action(appeal).case
        return {"id": case.pk, "revision": case.revision, "category": case.category}

    def get_action(self, appeal) -> CaseActionSerializer:
        return CaseActionSerializer(self._action(appeal)).data


class AppealChange(serializers.Serializer):
    revision = serializers.IntegerField(min_value=0)
    state = serializers.ChoiceField(choices=["upheld", "reversed", "modified", "referred"])
    note = serializers.CharField(max_length=10000)
    expires_at = serializers.DateTimeField(required=False)


class AppealViewSet(
    PrivateResponse, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet
):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = AppealStatus

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Appeal.objects.none()
        return Appeal.objects.filter(appellant=self.request.user).order_by("-created_at", "id")

    @extend_schema(request=AppealInput, responses={201: AppealStatus})
    def create(self, request):
        serializer = AppealInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        obj = services.appeal(request.user, serializer.validated_data, request)
        return Response(AppealStatus(obj).data, status=201)


class AppealReviewViewSet(
    PrivateResponse, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet
):
    permission_classes = [StaffPermission]
    staff_permission = "review_appeals"
    serializer_class = AppealStatus
    queryset = Appeal.objects.select_related(
        "account_action__case", "content_action__case"
    ).order_by("created_at", "id")

    def get_serializer_class(self):
        if self.action == "retrieve":
            return StaffAppealDetail
        return super().get_serializer_class()

    @extend_schema(responses=AppealStatus)
    @action(detail=True, methods=["post"], serializer_class=AppealChange)
    def decide(self, request, pk=None):
        obj = services.review_appeal(request.user, pk, validated(self, request), request)
        return Response(AppealStatus(obj).data)


class AuditSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditEvent
        fields = ["id", "actor", "case", "event", "target", "request_id", "detail", "created_at"]
        read_only_fields = fields


class AuditViewSet(
    PrivateResponse, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet
):
    permission_classes = [StaffPermission]
    staff_permission = "read_audit"
    serializer_class = AuditSerializer
    queryset = AuditEvent.objects.order_by("-created_at", "id")


class NoticeSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    kind = serializers.CharField()
    expires_at = serializers.DateTimeField(allow_null=True)
    ended_at = serializers.DateTimeField(allow_null=True)
    created_at = serializers.DateTimeField()


class Notices(PrivateResponse, generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = NoticeSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return AccountEnforcement.objects.none()
        return AccountEnforcement.objects.filter(account=self.request.user).order_by(
            "-created_at", "id"
        )


class RestrictedAuthentication(Authentication):
    def get_user(self, token):
        from rest_framework_simplejwt.authentication import JWTAuthentication
        from apps.accounts.sessions import valid_session

        user = JWTAuthentication.get_user(self, token)
        valid_session(token, user, allow_restricted=True)
        return user


AppealViewSet.authentication_classes = [RestrictedAuthentication]
Notices.authentication_classes = [RestrictedAuthentication]


class ReviewAccessInput(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(max_length=128, write_only=True)


class ReviewAccess(PrivateResponse, generics.GenericAPIView):
    serializer_class = ReviewAccessInput
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_classes = [AccountOperationThrottle]
    account_operation = "review_access"
    account_rate_scope = "staff_mfa"

    @extend_schema(
        responses={
            200: inline_serializer(
                name="ReviewAccessResult", fields={"access": serializers.CharField()}
            ),
            403: {"$ref": "#/components/schemas/NoctaError"},
        }
    )
    def post(self, request):
        from django.contrib.auth import authenticate
        from apps.accounts.sessions import issue_session

        data = validated(self, request)
        user = authenticate(username=data["username"], password=data["password"])
        if user is None:
            raise PermissionDenied("Authentication failed")
        token = issue_session(user, restricted=True)
        services.audit(user, "review.access", user, request=request)
        return Response({"access": str(token.access_token)})


class StaffRoleInput(serializers.Serializer):
    account = serializers.PrimaryKeyRelatedField(
        queryset=get_user_model().objects.filter(is_staff=True, is_active=True)
    )
    roles = serializers.ListField(
        child=serializers.ChoiceField(
            choices=["Moderator", "Senior moderator", "Copyright reviewer", "Auditor"]
        ),
        max_length=4,
    )
    reason = serializers.CharField(max_length=1000)
    confirm = serializers.BooleanField()


class StaffRoles(PrivateResponse, generics.GenericAPIView):
    serializer_class = StaffRoleInput
    permission_classes = [StaffPermission]
    staff_permission = "manage_staff"

    @extend_schema(
        responses=inline_serializer(
            name="StaffRolesResult", fields={"detail": serializers.CharField()}
        )
    )
    @transaction.atomic
    def post(self, request):
        from django.contrib.auth.models import Group
        from apps.accounts.sessions import revoke_all_sessions

        if not request.user.is_superuser:
            raise PermissionDenied("Only administrators manage roles")
        data = validated(self, request)
        target_id = data["account"].pk
        users = get_user_model().objects
        locked = {
            user.pk: user
            for user in users.select_for_update()
            .filter(pk__in=[request.user.pk, target_id])
            .order_by("pk")
        }
        actor = locked.get(request.user.pk)
        if actor is None or not actor.is_superuser:
            raise PermissionDenied("Only administrators manage roles")
        services.authorize(actor, self.staff_permission)
        valid_session(request.auth or {}, actor, lock=True)
        if not cache.get(mfa_key(request, user=actor)):
            raise StaffMFAVerificationRequired()

        target = locked.get(target_id)
        if (
            not data["confirm"]
            or target is None
            or target.pk == actor.pk
            or not target.is_active
            or not target.is_staff
            or target.is_superuser
        ):
            raise ValidationError("Choose a different non-superuser staff account and confirm")
        groups = Group.objects.filter(name__in=data["roles"])
        if groups.count() != len(set(data["roles"])):
            raise ValidationError("Initialize moderation roles first")
        target.groups.set(groups)
        target.user_permissions.clear()
        revoke_all_sessions(target)
        services.audit(
            actor,
            "staff.roles.changed",
            target,
            request=request,
            roles=data["roles"],
            reason=data["reason"],
        )
        return Response({"detail": "Staff roles updated; sessions revoked"})


class ContentNoticeSerializer(NoticeSerializer):
    track = serializers.UUIDField(source="track_id", allow_null=True)
    playlist = serializers.UUIDField(source="playlist_id", allow_null=True)
    comment = serializers.UUIDField(source="comment_id", allow_null=True)
    repost = serializers.UUIDField(source="repost_id", allow_null=True)


class ContentNotices(PrivateResponse, generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated]
    authentication_classes = [RestrictedAuthentication]
    serializer_class = ContentNoticeSerializer

    def get_queryset(self):
        from django.db.models import Q

        if getattr(self, "swagger_fake_view", False):
            return ContentRestriction.objects.none()
        user = self.request.user
        return ContentRestriction.objects.filter(
            Q(track__owner=user)
            | Q(playlist__owner=user)
            | Q(comment__user=user)
            | Q(repost__user=user)
        ).order_by("-created_at", "id")


class LinkReportInput(serializers.Serializer):
    revision = serializers.IntegerField(min_value=0)
    report = serializers.PrimaryKeyRelatedField(queryset=Report.objects.all())
    reason = serializers.CharField(max_length=1000)


class CaseLink(PrivateResponse, generics.GenericAPIView):
    permission_classes = [StaffPermission]
    serializer_class = LinkReportInput

    @extend_schema(responses=CaseSerializer)
    @transaction.atomic
    def post(self, request, pk):
        from .models import Report

        data = validated(self, request)
        case = services.locked_case(request.user, pk, data["revision"], "review_cases")
        report = Report.objects.select_for_update().get(pk=data["report"].pk)
        if (
            services.target_data(report) != services.target_data(case)
            or report.reason != case.category
        ):
            raise ValidationError(
                "Only related reports for the same target and category may be linked"
            )
        previous = str(report.case_id)
        report.case = case
        report.save()
        services.advance(case)
        services.audit(
            request.user,
            "report.linked",
            report,
            case,
            request,
            previous_case=previous,
            reason=data["reason"],
        )
        return Response(CaseSerializer(case).data)


class CaseHistory(PrivateResponse, generics.ListAPIView):
    serializer_class = AuditSerializer
    permission_classes = [StaffPermission]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return AuditEvent.objects.none()
        get_object_or_404(Case, pk=self.kwargs["pk"])
        return AuditEvent.objects.filter(case_id=self.kwargs["pk"]).order_by("created_at", "id")
