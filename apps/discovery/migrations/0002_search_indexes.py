from django.db import migrations
from django.contrib.postgres.search import SearchVector


def install(apps, schema_editor):
    schema_editor.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    for app, model, fields, heading, prefix in [
        ("catalog", "Track", ["title", "description", "genre", "tags"], "title", "track"),
        ("catalog", "Playlist", ["title", "description"], "title", "playlist"),
        (
            "accounts",
            "User",
            ["username", "first_name", "last_name", "biography"],
            "username",
            "profile",
        ),
    ]:
        cls = apps.get_model(app, model)
        qs = cls.objects.annotate(document=SearchVector(*fields, config="simple"))
        compiler = qs.query.get_compiler(connection=schema_editor.connection)
        expression, params = compiler.compile(qs.query.annotations["document"])
        table = cls._meta.db_table
        expression = expression.replace('"' + table + '".', "")
        schema_editor.execute(
            f'CREATE INDEX {prefix}_fts_gin ON "{table}" USING gin (({expression}))', params
        )
        schema_editor.execute(
            f'CREATE INDEX {prefix}_heading_trgm ON "{table}" USING gin (lower("{heading}") gin_trgm_ops)'
        )
    schema_editor.execute("CREATE INDEX discovery_tags_gin ON catalog_track USING gin(tags)")
    schema_editor.execute(
        "CREATE INDEX discovery_publication ON catalog_track(published_at DESC, id) WHERE visibility='public' AND status='published' AND NOT deleted AND NOT taken_down"
    )


def uninstall(apps, schema_editor):
    for name in [
        "track_fts_gin",
        "playlist_fts_gin",
        "profile_fts_gin",
        "track_heading_trgm",
        "playlist_heading_trgm",
        "profile_heading_trgm",
        "discovery_tags_gin",
        "discovery_publication",
    ]:
        schema_editor.execute(f"DROP INDEX IF EXISTS {name}")


class Migration(migrations.Migration):
    dependencies = [("discovery", "0001_initial")]
    operations = [migrations.RunPython(install, uninstall)]
