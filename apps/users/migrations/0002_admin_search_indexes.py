# Built concurrently, so a large users table keeps taking writes while the indexes
# build (docs/ARCHITECTURE.md#indexes). CONCURRENTLY cannot run in a transaction.

import django.contrib.postgres.indexes
import django.db.models.functions.text
from django.contrib.postgres.operations import AddIndexConcurrently
from django.db import migrations
from django.db import models


class Migration(migrations.Migration):
    atomic = False

    dependencies = [
        ("users", "0001_initial"),
    ]

    operations = [
        AddIndexConcurrently(
            model_name="user",
            index=models.Index(
                django.contrib.postgres.indexes.OpClass(
                    django.db.models.functions.text.Upper("email"),
                    name="text_pattern_ops",
                ),
                name="users_user_email_upper_idx",
            ),
        ),
        AddIndexConcurrently(
            model_name="user",
            index=models.Index(
                django.contrib.postgres.indexes.OpClass(
                    django.db.models.functions.text.Upper("name"),
                    name="text_pattern_ops",
                ),
                name="users_user_name_upper_idx",
            ),
        ),
    ]
