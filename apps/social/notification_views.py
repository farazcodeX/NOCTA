from collections.abc import Mapping

from django.db import transaction
from django.utils import timezone
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema, OpenApiParameter
from rest_framework import generics, permissions, serializers
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from .models import Notification, NotificationPreference
from .preferences import CATEGORY_KINDS
from .policy import notifications
from .serializers import NotificationSerializer


class CountSerializer(serializers.Serializer):
    count = serializers.IntegerField()


class BulkSerializer(serializers.Serializer):
    ids = serializers.ListField(child=serializers.UUIDField(), min_length=1, max_length=100)


class NotificationBase(generics.GenericAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = NotificationSerializer
    filter_backends = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "social_notification"

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Notification.objects.none()
        return notifications(self.request.user).order_by("-created_at", "-id")

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response["Cache-Control"] = "private, no-store"
        return response


class NotificationFilters(serializers.Serializer):
    status = serializers.ChoiceField(choices=["all", "unread", "read"], default="all")
    category = serializers.ChoiceField(choices=["all", "social", "music"], default="all")


class NotificationList(NotificationBase, generics.ListAPIView):
    def get_queryset(self):
        rows = super().get_queryset()
        filters = NotificationFilters(data=self.request.query_params)
        filters.is_valid(raise_exception=True)
        status = filters.validated_data["status"]
        category = filters.validated_data["category"]
        if status != "all":
            rows = rows.filter(read_at__isnull=status == "unread")
        if category in CATEGORY_KINDS:
            rows = rows.filter(kind__in=CATEGORY_KINDS[category])
        return rows

    @extend_schema(
        parameters=[
            OpenApiParameter("status", str, enum=["all", "unread", "read"]),
            OpenApiParameter("category", str, enum=["all", "social", "music"]),
        ]
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class ReadAllSerializer(serializers.Serializer):
    before = serializers.DateTimeField()


class ReadAll(NotificationBase):
    @extend_schema(request=ReadAllSerializer, responses=CountSerializer)
    @transaction.atomic
    def post(self, request):
        payload = ReadAllSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        cutoff = min(payload.validated_data["before"], timezone.now())
        count = (
            self.get_queryset()
            .filter(created_at__lte=cutoff, read_at__isnull=True)
            .update(read_at=timezone.now())
        )
        return Response({"count": count})


class UnreadSerializer(CountSerializer):
    as_of = serializers.DateTimeField()


class UnreadCount(NotificationBase):
    serializer_class = UnreadSerializer

    @extend_schema(responses=UnreadSerializer)
    def get(self, request):
        cutoff = timezone.now()
        return Response(
            {
                "count": self.get_queryset()
                .filter(created_at__lte=cutoff, read_at__isnull=True)
                .count(),
                "as_of": cutoff,
            }
        )


class ReadNotification(NotificationBase):
    @extend_schema(responses=NotificationSerializer)
    def get(self, request, pk):
        return Response(self.get_serializer(get_object_or_404(self.get_queryset(), pk=pk)).data)

    @extend_schema(request=None, responses=NotificationSerializer)
    @transaction.atomic
    def post(self, request, pk):
        row = get_object_or_404(self.get_queryset(), pk=pk)
        Notification.objects.filter(pk=row.pk, read_at__isnull=True).update(read_at=timezone.now())
        row.refresh_from_db()
        return Response(self.get_serializer(row).data)

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        row = get_object_or_404(Notification, pk=pk, recipient=request.user)
        Notification.objects.filter(pk=row.pk).update(dismissed=True)
        return Response(status=204)


class BulkRead(NotificationBase):
    @extend_schema(
        request=BulkSerializer,
        responses={200: CountSerializer, 404: {"$ref": "#/components/schemas/NoctaError"}},
    )
    @transaction.atomic
    def post(self, request):
        payload = BulkSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        ids = set(payload.validated_data["ids"])
        rows = self.get_queryset().filter(pk__in=ids)
        if rows.count() != len(ids):
            from rest_framework.exceptions import NotFound

            raise NotFound("One or more notifications unavailable")
        updated = rows.filter(read_at__isnull=True).update(read_at=timezone.now())
        return Response({"count": updated})


class NotificationPreferenceSerializer(serializers.Serializer):
    social = serializers.BooleanField()
    music = serializers.BooleanField()

    def to_internal_value(self, data):
        if isinstance(data, Mapping):
            errors = {
                key: "Unknown preference." if key not in self.fields else "Use a JSON boolean."
                for key, value in data.items()
                if key not in self.fields or type(value) is not bool
            }
            if errors:
                raise serializers.ValidationError(errors)
            if not data:
                raise serializers.ValidationError(
                    {"non_field_errors": ["Provide at least one preference."]}
                )
        return super().to_internal_value(data)


class NotificationPreferences(NotificationBase):
    serializer_class = NotificationPreferenceSerializer

    @extend_schema(responses=NotificationPreferenceSerializer)
    def get(self, request):
        preferences = NotificationPreference.objects.filter(user=request.user).first()
        return Response(self.get_serializer(preferences or NotificationPreference()).data)

    @extend_schema(
        request=NotificationPreferenceSerializer, responses=NotificationPreferenceSerializer
    )
    @transaction.atomic
    def patch(self, request):
        payload = self.get_serializer(data=request.data, partial=True)
        payload.is_valid(raise_exception=True)
        preferences, _ = NotificationPreference.objects.get_or_create(user=request.user)
        NotificationPreference.objects.filter(pk=preferences.pk).update(**payload.validated_data)
        preferences.refresh_from_db()
        return Response(self.get_serializer(preferences).data)
