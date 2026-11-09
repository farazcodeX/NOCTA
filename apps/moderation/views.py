from django.db import transaction
from django.db.models import F
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import permissions, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from .models import ModerationAction, Report
from .serializers import ReportSerializer, ResolutionSerializer


class ReportViewSet(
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
            if self.request.user.is_staff
            else Report.objects.filter(reporter=self.request.user)
        )
        return qs.select_related("track", "playlist", "account").order_by("-created_at", "id")

    def perform_create(self, serializer):
        serializer.save(reporter=self.request.user)

    @action(
        detail=True,
        methods=["post"],
        serializer_class=ResolutionSerializer,
        permission_classes=[permissions.IsAdminUser],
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
            if choice == "takedown":
                target = report.track or report.playlist
                if not target:
                    raise ValidationError("Takedown requires a track or playlist")
                type(target).objects.filter(pk=target.pk).update(taken_down=True)
            if choice == "suspend":
                if (
                    not report.account
                    or report.account.is_superuser
                    or report.account_id == request.user.pk
                ):
                    raise ValidationError("Cannot suspend this account")
                type(report.account).objects.filter(pk=report.account_id).update(
                    is_active=False, token_version=F("token_version") + 1
                )
            report.status = {"investigate": "investigating", "dismiss": "dismissed"}.get(
                choice, "resolved"
            )
            report.save(update_fields=["status", "updated_at"])
            ModerationAction.objects.create(
                report=report,
                staff=request.user,
                action=choice,
                note=serializer.validated_data["note"],
            )
        return Response({"status": report.status})


ReportViewSet.resolve = extend_schema(
    responses=inline_serializer(name="ReportResolution", fields={"status": serializers.CharField()})
)(ReportViewSet.resolve)
