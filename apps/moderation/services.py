"""All moderation writes use actor locks, case revisions and transactional audit."""

from datetime import timedelta
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from apps.catalog.services import Conflict
from .models import (
    TARGETS,
    Report,
    Case,
    CopyrightComplaint,
    ContentRestriction,
    AccountEnforcement,
    Appeal,
    AuditEvent,
    Evidence,
)


def audit(actor, event, obj, case=None, request=None, **detail):
    return AuditEvent.objects.create(
        actor=actor,
        event=event,
        target=str(obj.pk),
        case=case,
        detail=detail,
        request_id=str(getattr(request, "request_id", ""))[:64],
    )


def authorize(actor, permission):
    if not actor.is_active or not actor.is_staff or not actor.has_perm("moderation." + permission):
        raise PermissionDenied("Moderation permission required")


def target_data(obj):
    return {name + "_id": getattr(obj, name + "_id") for name in TARGETS}


def owner(obj):
    if obj.account_id:
        return obj.account
    target = next(getattr(obj, n) for n in TARGETS if getattr(obj, n + "_id"))
    return getattr(target, "owner", None) or target.user


def hold(case):
    if case.track_id:
        from apps.audio.models import MediaVersion

        versions = list(MediaVersion.objects.filter(track_id=case.track_id))
        for version in versions:
            Evidence.objects.get_or_create(
                case=case,
                version=version,
                defaults={
                    "metadata": {
                        "owner": str(case.track.owner_id),
                        "track": str(case.track_id),
                        "sha256": version.sha256 if hasattr(version, "sha256") else "",
                        "state": version.state,
                    }
                },
            )
        if not versions:
            Evidence.objects.get_or_create(
                case=case,
                version=None,
                defaults={
                    "metadata": {"owner": str(case.track.owner_id), "track": str(case.track_id)}
                },
            )
    elif not case.evidence.exists():
        target = next(getattr(case, n) for n in TARGETS if getattr(case, n + "_id"))
        Evidence.objects.create(
            case=case,
            metadata={
                "target": str(target.pk),
                "owner": str(owner(case).pk),
                "text": getattr(target, "body", "")[:2000],
            },
        )


@transaction.atomic
def submit_report(user, data, request=None):
    get_user_model().objects.select_for_update(no_key=True).get(pk=user.pk)
    target = {n: data[n] for n in TARGETS if data.get(n)}
    previous = (
        Report.objects.filter(reporter=user, reason=data["reason"], **target)
        .exclude(status="withdrawn")
        .first()
    )
    if previous:
        if previous.details != data["details"]:
            raise Conflict("Report already exists for this target and category")
        return previous
    for name, value in target.items():
        if name != "account":
            get_object_or_404(type(value).objects.select_for_update(no_key=True), pk=value.pk)
    case = Case.objects.create(category=data["reason"], **target)
    report = Report.objects.create(reporter=user, case=case, **data)
    hold(case)
    audit(user, "report.created", report, case, request)
    return report


@transaction.atomic
def withdraw(user, report, request=None):
    if report.case_id:
        Case.objects.select_for_update(no_key=True).get(pk=report.case_id)
    report = Report.objects.select_for_update().get(pk=report.pk, reporter=user)
    if report.status == "withdrawn":
        return report
    if report.status != "open" or (report.case and report.case.state != "open"):
        raise ValidationError("Report is no longer eligible for withdrawal")
    report.status = "withdrawn"
    report.save()
    audit(user, "report.withdrawn", report, report.case, request)
    return report


@transaction.atomic
def submit_copyright(user, data, request=None):
    get_user_model().objects.select_for_update(no_key=True).get(pk=user.pk)
    previous = CopyrightComplaint.objects.filter(claimant=user, key=data["key"]).first()
    track = data.pop("track")
    if previous:
        if previous.case.track_id != track.pk or any(
            getattr(previous, n) != v for n, v in data.items()
        ):
            raise Conflict("Complaint key has a different payload")
        return previous
    get_object_or_404(type(track).objects.select_for_update(no_key=True), pk=track.pk)
    case = Case.objects.create(category="copyright", track=track)
    complaint = CopyrightComplaint.objects.create(
        claimant=user,
        case=case,
        policy={
            "required_fields": settings.NOCTA_COPYRIGHT_REQUIRED_FIELDS,
            "declarations": settings.NOCTA_COPYRIGHT_DECLARATIONS,
        },
        **data,
    )
    hold(case)
    audit(user, "copyright.submitted", complaint, case, request)
    return complaint


def locked_case(actor, pk, revision, permission):
    authorize(actor, permission)
    case = get_object_or_404(Case.objects.select_for_update(no_key=True), pk=pk)
    if case.revision != revision:
        raise Conflict("Case revision changed; reload and retry")
    return case


def advance(case):
    case.revision += 1
    case.save()


@transaction.atomic
def transition(actor, pk, data, request=None):
    case = locked_case(actor, pk, data["revision"], "review_cases")
    state = data.get("state")
    if state:
        allowed = {
            "open": {"investigating", "dismissed"},
            "investigating": {"escalated", "resolved", "dismissed"},
            "escalated": {"investigating", "resolved", "dismissed"},
            "resolved": {"investigating"},
            "dismissed": {"investigating"},
        }
        if state not in allowed[case.state]:
            raise ValidationError("Invalid case transition")
        if case.state in {"resolved", "dismissed"} or state in {"resolved", "dismissed"}:
            if not data.get("note"):
                raise ValidationError("Resolution or reopening reason required")
        case.state = state
        if state in {"resolved", "dismissed"}:
            case.resolution = data["note"]
            Report.objects.filter(case=case).exclude(status="withdrawn").update(status=state)
    if "assignee" in data:
        assignee = data["assignee"]
        if assignee and (
            not assignee.is_staff
            or not assignee.is_active
            or not assignee.has_perm("moderation.review_cases")
        ):
            raise ValidationError("Choose an eligible moderator")
        case.assignee = assignee
    if not state and "assignee" not in data and not data.get("note"):
        raise ValidationError("Provide a transition, assignment or note")
    advance(case)
    audit(
        actor,
        "case.changed",
        case,
        case,
        request,
        state=case.state,
        assignee=str(case.assignee_id or ""),
        note=data.get("note", ""),
        evidence=data.get("evidence_references", []),
        revision=case.revision,
    )
    return case


@transaction.atomic
def enforce(actor, pk, data, request=None):
    account = data["scope"] == "account"
    case = locked_case(
        actor, pk, data["revision"], "enforce_accounts" if account else "enforce_content"
    )
    if case.category == "copyright":
        authorize(actor, "review_copyright")
        complaint = CopyrightComplaint.objects.filter(case=case).first()
        if complaint and complaint.state not in {"accepted", "restricted"}:
            raise ValidationError("Accept the complaint before restricting content")
    if not data["confirm"]:
        raise ValidationError("Explicit confirmation required")
    kind = data["kind"]
    expires = data.get("expires_at")
    if expires and expires <= timezone.now():
        raise ValidationError("Expiry must be in the future")
    if account:
        if not case.account_id or kind not in {
            "warning",
            "suspend",
            "upload",
            "publish",
            "comment",
            "interaction",
        }:
            raise ValidationError("Invalid account action")
        target = case.account
        if target.is_staff or target.is_superuser or target.pk == actor.pk:
            raise PermissionDenied("Privileged accounts require administrator recovery procedures")
        get_user_model().objects.select_for_update(no_key=True).get(pk=target.pk)
        obj, created = AccountEnforcement.objects.get_or_create(
            case=case,
            kind=kind,
            defaults={
                "actor": actor,
                "account": target,
                "reason": data["reason"],
                "expires_at": expires,
            },
        )
        if created and kind == "suspend":
            from apps.accounts.sessions import revoke_all_sessions

            revoke_all_sessions(target)
    else:
        if (
            case.account_id
            or kind not in {"hide", "quarantine", "comments"}
            or (kind == "comments" and not case.track_id)
        ):
            raise ValidationError("Invalid content action")
        if case.track_id:
            from apps.catalog.models import Track

            Track.objects.select_for_update(no_key=True).get(pk=case.track_id)
        obj, created = ContentRestriction.objects.get_or_create(
            case=case,
            kind=kind,
            defaults={
                "actor": actor,
                "reason": data["reason"],
                "expires_at": expires,
                **target_data(case),
            },
        )
        if created:
            hold(case)
            CopyrightComplaint.objects.filter(case=case, state="accepted").update(
                state="restricted"
            )
    if not created:
        raise Conflict("An action of this kind already exists for the case")
    advance(case)
    audit(
        actor, "account.enforced" if account else "content.enforced", obj, case, request, kind=kind
    )
    return obj


@transaction.atomic
def restore(actor, pk, data, request=None):
    case = locked_case(
        actor,
        pk,
        data["revision"],
        "enforce_accounts" if data["scope"] == "account" else "enforce_content",
    )
    model = AccountEnforcement if data["scope"] == "account" else ContentRestriction
    obj = get_object_or_404(model.objects.select_for_update(), pk=data["action"], case=case)
    if not data["confirm"]:
        raise ValidationError("Explicit confirmation required")
    if obj.ended_at is None:
        obj.ended_at = timezone.now()
        obj.save()
        advance(case)
        audit(actor, "action.restored", obj, case, request, reason=data["reason"])
    return obj


@transaction.atomic
def decide_copyright(actor, pk, data, request=None):
    complaint = get_object_or_404(CopyrightComplaint, pk=pk)
    case = locked_case(actor, complaint.case_id, data["revision"], "review_copyright")
    complaint = CopyrightComplaint.objects.select_for_update().get(pk=pk)
    transitions = {
        "submitted": {"review", "rejected"},
        "review": {"information", "accepted", "rejected"},
        "information": {"review", "rejected"},
        "accepted": {"resolved"},
        "restricted": {"resolved"},
        "rejected": {"review"},
        "resolved": {"review"},
    }
    if data["state"] not in transitions[complaint.state]:
        raise ValidationError("Invalid copyright transition")
    complaint.state = data["state"]
    complaint.save()
    advance(case)
    audit(
        actor,
        "copyright.decision",
        complaint,
        case,
        request,
        state=complaint.state,
        note=data["note"],
    )
    return complaint


@transaction.atomic
def appeal(user, data, request=None):
    get_user_model().objects.select_for_update(no_key=True).get(pk=user.pk)
    model = AccountEnforcement if data.get("account_action") else ContentRestriction
    obj = data.get("account_action") or data.get("content_action")
    obj = model.objects.select_for_update().get(pk=obj.pk)
    if owner(obj.case).pk != user.pk or obj.created_at < timezone.now() - timedelta(
        days=settings.NOCTA_APPEAL_DAYS
    ):
        raise ValidationError("Action is not eligible for this appeal")
    field = "account_action" if model == AccountEnforcement else "content_action"
    if Appeal.objects.filter(**{field: obj}).exists():
        raise Conflict("An appeal already exists")
    result = Appeal.objects.create(appellant=user, **data)
    audit(user, "appeal.submitted", result, obj.case, request)
    return result


@transaction.atomic
def review_appeal(actor, pk, data, request=None):
    obj = get_object_or_404(Appeal, pk=pk)
    restriction = obj.account_action or obj.content_action
    case = locked_case(actor, restriction.case_id, data["revision"], "review_appeals")
    authorize(actor, "enforce_accounts" if obj.account_action_id else "enforce_content")
    if case.category == "copyright":
        authorize(actor, "review_copyright")
    if restriction.actor_id == actor.pk or obj.appellant_id == actor.pk:
        raise PermissionDenied("Independent reviewer required")
    obj = Appeal.objects.select_for_update().get(pk=pk)
    if obj.state not in {"pending", "referred"}:
        raise ValidationError("Appeal already decided")
    if data["state"] == "modified":
        expiry = data.get("expires_at")
        if (
            not expiry
            or expiry <= timezone.now()
            or (restriction.expires_at and expiry >= restriction.expires_at)
        ):
            raise ValidationError("Modification requires a shorter future expiry")
        restriction.expires_at = expiry
        restriction.save()
    if data["state"] == "reversed" and restriction.ended_at is None:
        restriction.ended_at = timezone.now()
        restriction.save()
    obj.state = data["state"]
    obj.decision = data["note"]
    obj.save()
    advance(case)
    audit(actor, "appeal.reviewed", obj, case, request, state=obj.state, note=data["note"])
    return obj


@transaction.atomic
def expire():
    count = 0
    for model in (ContentRestriction, AccountEnforcement):
        for obj in model.objects.select_for_update().filter(
            ended_at__isnull=True, expires_at__lte=timezone.now()
        ):
            obj.ended_at = obj.expires_at
            obj.save()
            audit(None, "action.expired", obj, obj.case)
            count += 1
    return count
