from django.contrib.postgres.operations import AddIndexConcurrently
from django.db import migrations, models
from django.db.models.functions import Upper


class Migration(migrations.Migration):
    atomic = False
    dependencies = [("accounts", "0004_api_rate_bucket")]
    operations = [
        AddIndexConcurrently(
            model_name="user",
            index=models.Index(Upper("username"), name="user_username_iexact_idx"),
        ),
        AddIndexConcurrently(
            model_name="user",
            index=models.Index(Upper("email"), name="user_email_iexact_idx"),
        ),
    ]
