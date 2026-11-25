"""Public policy first, then indexed matching and deterministic ranking."""

import unicodedata
from datetime import timedelta
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.postgres.search import SearchVector, SearchQuery, SearchRank, TrigramSimilarity
from django.db.models import (
    Prefetch,
    Q,
    Value,
    F,
    Case,
    When,
    FloatField,
    CharField,
    DateTimeField,
    Exists,
    OuterRef,
    Sum,
)
from django.db.models.functions import Lower, Cast, Coalesce
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from apps.catalog.models import Track, Playlist
from apps.moderation.policy import visible, restricted_accounts


def normalize(value):
    return " ".join(unicodedata.normalize("NFKC", value).lower().split())


def query_text(raw):
    if (
        len(raw) > 200
        or len(raw.split()) > 12
        or any(unicodedata.category(c) == "Cc" and not c.isspace() for c in raw)
    ):
        raise ValidationError(
            {"q": "Use at most200characters and12words, without control characters"}
        )
    text = normalize(raw)
    if len(text) > 200 or len(text.split()) > 12:
        raise ValidationError({"q": "Normalized query exceeds search limits"})
    if text and len(text) < 2:
        raise ValidationError({"q": "Use at least2characters"})
    return text


def public_tracks():
    return (
        visible(Track.objects.all(), "track")
        .filter(
            visibility="public",
            status="published",
            deleted=False,
            taken_down=False,
            owner__is_active=True,
            owner__private=False,
            audio__state="ready",
        )
        .select_related("owner", "audio")
        .prefetch_related(
            Prefetch(
                "artists", queryset=get_user_model().objects.exclude(pk__in=restricted_accounts())
            )
        )
    )


def public_playlists():
    return (
        visible(Playlist.objects.all(), "playlist")
        .filter(
            visibility="public",
            deleted=False,
            taken_down=False,
            owner__is_active=True,
            owner__private=False,
        )
        .select_related("owner")
    )


def public_profiles():
    return (
        get_user_model()
        .objects.filter(private=False, is_active=True)
        .exclude(pk__in=restricted_accounts())
    )


def matched(qs, text, fields, heading, extra=None, candidates=None):
    vector = SearchVector(*fields, config="simple")
    query = SearchQuery(text, config="simple", search_type="plain")
    qs = qs.alias(document=vector).annotate(heading=Lower(heading))
    predicate = Q(document=query) | Q(heading__contains=text)
    if len(text) >= 3:
        predicate |= Q(heading__trigram_similar=text)
    if extra is not None:
        qs = qs.alias(credit_match=Exists(extra))
        predicate |= Q(credit_match=True)
    weighted = None
    for name in fields:
        weight = "A" if name == heading else ("D" if name in {"description", "biography"} else "B")
        part = SearchVector(name, config="simple", weight=weight)
        weighted = part if weighted is None else weighted + part
    score = (
        Case(
            When(heading=text, then=Value(100.0)),
            When(heading__startswith=text, then=Value(50.0)),
            When(heading__contains=text, then=Value(20.0)),
            default=Value(0.0),
            output_field=FloatField(),
        )
        + SearchRank(weighted, query)
        + TrigramSimilarity(Lower(heading), Value(text))
    )
    if extra is not None:
        score += Case(
            When(credit_match=True, then=Value(10.0)), default=Value(0.0), output_field=FloatField()
        )
    if candidates is not None:
        predicate = Q(pk__in=candidates)
    return qs.filter(predicate).annotate(rank=score)


def search(text, kind):
    profiles = matched(
        public_profiles(), text, ["username", "first_name", "last_name", "biography"], "username"
    )
    if kind == "track":
        credits = profiles.filter(Q(credits=OuterRef("pk")) | Q(pk=OuterRef("owner_id")))
        fields = ["title", "description", "genre", "tags"]
        own = matched(public_tracks(), text, fields, "title").order_by().values("pk")
        ids = own.union(
            Track.objects.filter(artists__in=profiles.values("pk")).values("pk"),
            Track.objects.filter(owner__in=profiles.values("pk")).values("pk"),
        )
        return matched(public_tracks(), text, fields, "title", credits, ids)
    if kind == "playlist":
        own = (
            matched(public_playlists(), text, ["title", "description"], "title")
            .order_by()
            .values("pk")
        )
        ids = own.union(Playlist.objects.filter(owner__in=profiles.values("pk")).values("pk"))
        return matched(
            public_playlists(),
            text,
            ["title", "description"],
            "title",
            profiles.filter(pk=OuterRef("owner_id")),
            ids,
        )
    if kind == "artist":
        eligible = public_tracks().filter(Q(owner_id=OuterRef("pk")) | Q(artists=OuterRef("pk")))
        return profiles.filter(Exists(eligible))
    return profiles


def filtered(qs, params):
    if params.get("genre"):
        qs = qs.filter(genre=normalize(params["genre"]))
    if params.get("tag"):
        qs = qs.filter(tags__contains=[normalize(params["tag"])])
    if params.get("artist"):
        qs = qs.filter(
            Exists(public_profiles().filter(pk=params["artist"], credits=OuterRef("pk")))
        )
    for arg, field in [
        ("published_after", "published_at__gte"),
        ("published_before", "published_at__lte"),
        ("duration_min", "audio__duration__gte"),
        ("duration_max", "audio__duration__lte"),
    ]:
        if params.get(arg) is not None:
            qs = qs.filter(**{field: params[arg]})
    if params.get("title"):
        qs = qs.annotate(filter_title=Lower("title")).filter(
            filter_title__contains=normalize(params["title"])
        )
    return qs


def popularity(qs, trending=False):
    days = settings.NOCTA_TRENDING_DAYS if trending else settings.NOCTA_METRIC_RETENTION_DAYS
    since = timezone.localdate() - timedelta(days=days - 1)
    return qs.annotate(
        score=Coalesce(
            Sum(
                "daily_stats__plays",
                filter=Q(daily_stats__day__gte=since, daily_stats__day__lte=timezone.localdate()),
            ),
            0,
        )
    ).order_by("-score", F("published_at").desc(nulls_last=True), "id")


def unified(text, kinds, params):
    queries = []
    ordering = params.get("ordering", "relevance")
    if ordering != "relevance" and kinds != ["track"]:
        raise ValidationError("Non-relevance search sorting requires type=track")
    for kind in kinds:
        qs = search(text, kind)
        if kind == "track":
            qs = filtered(qs, params)
            if ordering in {"popular", "trending"}:
                qs = popularity(qs, ordering == "trending").annotate(
                    rank=Cast("score", FloatField())
                )
        if kind == "playlist" and params.get("creator"):
            qs = qs.filter(owner_id=params["creator"])
        heading = "username" if kind in {"profile", "artist"} else "title"
        description = "biography" if kind in {"profile", "artist"} else "description"
        date = "date_joined" if kind in {"profile", "artist"} else "published_at"
        qs = (
            qs.order_by()
            .annotate(
                entity_id=Cast("pk", CharField()),
                label=F(heading),
                summary=F(description),
                kind=Value(kind),
                sort_date=Cast(date, DateTimeField()),
                byline=Coalesce(
                    public_profiles()
                    .filter(credits=OuterRef("pk"))
                    .order_by("username", "id")
                    .values("username")[:1],
                    F("owner__username"),
                )
                if kind == "track"
                else Value("", output_field=CharField()),
                image_reference=F("avatar" if kind in {"profile", "artist"} else "artwork"),
                image_identity=F("username")
                if kind in {"profile", "artist"}
                else Cast("pk", CharField()),
            )
            .values(
                "entity_id",
                "label",
                "summary",
                "kind",
                "sort_date",
                "rank",
                "byline",
                "image_reference",
                "image_identity",
            )
        )
        queries.append(qs)
    order = ["-rank", "-sort_date", "kind", "entity_id"]
    if ordering in {"recent", "oldest"}:
        order = ["sort_date" if ordering == "oldest" else "-sort_date", "kind", "entity_id"]
    return queries[0].union(*queries[1:], all=True).order_by(*order)
