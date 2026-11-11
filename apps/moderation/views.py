from django.db import transaction
from django.db.models import F
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import permissions, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from .models import ModerationAction, Report
from .api import PrivateResponse, StaffPermission
from . import services
from .policy import require_capability
from .serializers import ReportSerializer, ResolutionSerializer


class ReportViewSet(
    PrivateResponse,
    viewsets.mixins.CreateModelMixin,
    viewsets.mixins.ListModelMixin,
    viewsets.mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = ReportSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Report.objects.none()
        qs = (
            Report.objects.all()
            if self.action == "resolve" and self.request.user.is_staff
            else Report.objects.filter(reporter=self.request.user)
        )
        return qs.select_related("track", "playlist", "account").order_by("-created_at", "id")

    def perform_create(self, serializer):
        require_capability(self.request.user, "interaction")
        serializer.instance = services.submit_report(
            self.request.user, serializer.validated_data, self.request
        )

    @action(
        detail=True,
        methods=["post"],
        serializer_class=ResolutionSerializer,
        permission_classes=[StaffPermission],
    )
    def resolve(self, request, pk=None):
        report = self.get_object()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        choice = serializer.validated_data["action"]
        with transaction.atomic():
            report = Report.objects.select_for_update().get(pk=report.pk)
            if report.status in {"resolved", "dismissed"}:
                raise ValidationError("Report already closed")
            services.authorize(
                request.user, "review_copyright" if report.reason == "copyright" else "review_cases"
            )
            if choice == "takedown":
                services.authorize(request.user, "enforce_content")
                target = report.track or report.playlist
                if not target:
                    raise ValidationError("Takedown requires a track or playlist")
                services.enforce(
                    request.user,
                    report.case_id,
                    {
                        "revision": report.case.revision,
                        "scope": "content",
                        "kind": "quarantine",
                        "reason": serializer.validated_data["note"],
                        "confirm": True,
                    },
                    request,
                )
            if choice == "suspend":
                services.authorize(request.user, "enforce_accounts")
                if (
                    not report.account
                    or report.account.is_staff
                    or report.account.is_superuser
                    or report.account_id == request.user.pk
                ):
                    raise ValidationError("Cannot suspend this account")
                services.enforce(
                    request.user,
                    report.case_id,
                    {
                        "revision": report.case.revision,
                        "scope": "account",
                        "kind": "suspend",
                        "reason": serializer.validated_data["note"],
                        "confirm": True,
                    },
                    request,
                )
                type(report.account).objects.filter(pk=report.account_id).update(
                    is_active=False, token_version=F("token_version") + 1
                )
            report.status = {"investigate": "investigating", "dismiss": "dismissed"}.get(
                choice, "resolved"
            )
            report.save(update_fields=["status", "updated_at"])
            services.audit(
                request.user,
                "legacy.report.decision",
                report,
                report.case,
                request,
                choice=choice,
                note=serializer.validated_data["note"],
            )
            ModerationAction.objects.create(
                report=report,
                staff=request.user,
                action=choice,
                note=serializer.validated_data["note"],
            )
        return Response({"status": report.status})

    @extend_schema(request=None, responses=ReportSerializer)
    @action(detail=True, methods=["post"])
    def withdraw(self, request, pk=None):
        obj = services.withdraw(request.user, self.get_object(), request)
        return Response(ReportSerializer(obj).data)


ReportViewSet.resolve = extend_schema(
    responses=inline_serializer(name="ReportResolution", fields={"status": serializers.CharField()})
)(ReportViewSet.resolve)
