"""Live enforcement predicates shared by catalog, media, discovery and social reads."""

from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied
from .models import AccountEnforcement, ContentRestriction, Evidence


def active(qs):
    return qs.filter(ended_at__isnull=True).filter(
        Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now())
    )


def restricted_accounts(*kinds):
    return active(AccountEnforcement.objects.filter(kind__in=kinds or ["suspend"])).values(
        "account_id"
    )


def content_ids(target, *kinds):
    return (
        active(ContentRestriction.objects.filter(kind__in=kinds or ["hide", "quarantine"]))
        .exclude(**{target + "__isnull": True})
        .values(target + "_id")
    )


def visible(qs, target):
    if target in {"track", "playlist", "account", "comment", "repost"}:
        qs = qs.exclude(pk__in=content_ids(target))
    if target in {"track", "playlist"}:
        qs = qs.exclude(owner_id__in=restricted_accounts())
    elif target in {"comment", "repost"}:
        qs = qs.exclude(user_id__in=restricted_accounts())
    return qs


def require_capability(user, kind):
    if active(AccountEnforcement.objects.filter(account=user, kind__in=["suspend", kind])).exists():
        raise PermissionDenied("Account capability restricted")


def require_content(target, kind="quarantine"):
    name = target._meta.model_name
    if active(
        ContentRestriction.objects.filter(**{name: target}, kind__in=[kind, "quarantine"])
    ).exists():
        raise PermissionDenied("Content restricted")


def require_no_hold(track):
    if Evidence.objects.filter(case__track=track).exists():
        raise PermissionDenied("Content retained for review")
