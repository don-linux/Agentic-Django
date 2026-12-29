# Encrypting sensitive fields

For national IDs, tax IDs or third-party tokens that a stolen dump must not reveal. The field stores [Fernet](https://cryptography.io/en/latest/fernet/) tokens, and a keyed hash in a second column finds a row by its value.

Run `uv add --no-sync cryptography` with `==`, then rebuild (`docker compose -f docker/dev/compose.yaml up -d --build`). Production does not start without the keys; development and tests use fixed ones:

```diff
# config/settings/env.py
-from pydantic import AfterValidator, BeforeValidator, SecretStr, ValidationError
+from pydantic import AfterValidator, BeforeValidator, Field, SecretStr, ValidationError
@@
     DJANGO_ALLOWED_HOSTS: CommaList
     CONN_MAX_AGE: int = 60
+    # Comma-separated Fernet keys: the first encrypts, all of them decrypt.
+    DJANGO_FIELD_ENCRYPTION_KEYS: Annotated[
+        list[RealSecret], NoDecode, BeforeValidator(split_commas), Field(min_length=1)
+    ]
+    DJANGO_SEARCH_HASH_KEY: RealSecret
```

```diff
# config/settings/base.py
 AUTH_USER_MODEL = "users.User"
+
+# For development and tests; production.py sets the real ones.
+FIELD_ENCRYPTION_KEYS = ["A" * 43 + "="]
+SEARCH_HASH_KEY = "development"
```

```diff
# config/settings/production.py
 ALLOWED_HOSTS = _env.DJANGO_ALLOWED_HOSTS
+FIELD_ENCRYPTION_KEYS = [
+    key.get_secret_value() for key in _env.DJANGO_FIELD_ENCRYPTION_KEYS
+]
+SEARCH_HASH_KEY = _env.DJANGO_SEARCH_HASH_KEY.get_secret_value()
```

```diff
# docker/prod/.env.example
 DJANGO_SECRET_KEY=change-me
+# Required: see docs/cookbook/encrypted-fields.md.
+DJANGO_FIELD_ENCRYPTION_KEYS=change-me
+DJANGO_SEARCH_HASH_KEY=change-me
```

The image build, the smoke test and the tests need values of their own:

```diff
# docker/prod/Dockerfile
     DJANGO_ADMIN_URL=collectstatic-admin/ \
+    DJANGO_FIELD_ENCRYPTION_KEYS=collectstatic \
+    DJANGO_SEARCH_HASH_KEY=collectstatic \
```

```diff
# scripts/smoke-production.sh
     -e "s/^DJANGO_SECRET_KEY=.*/DJANGO_SECRET_KEY=$(secret)/" \
+    -e "s/^DJANGO_FIELD_ENCRYPTION_KEYS=.*/DJANGO_FIELD_ENCRYPTION_KEYS=$(secret)/" \
+    -e "s/^DJANGO_SEARCH_HASH_KEY=.*/DJANGO_SEARCH_HASH_KEY=$(secret)/" \
```

```diff
# core/tests/production_settings.py
     "DJANGO_ADMIN_URL": "tests-admin/",
+    "DJANGO_FIELD_ENCRYPTION_KEYS": "tests-only-field-key",
+    "DJANGO_SEARCH_HASH_KEY": "tests-only-hash-key",
```

```diff
# core/tests/test_settings_env.py
     "DJANGO_MAILER_PORT": "2525",
+    "DJANGO_FIELD_ENCRYPTION_KEYS": "other-tests-only-field-key",
```

The field:

```python
# core/fields.py
from __future__ import annotations

import hmac
from functools import cache
from typing import TYPE_CHECKING, override

from cryptography.fernet import Fernet, MultiFernet
from django.conf import settings
from django.db import models

if TYPE_CHECKING:
    from django.db.backends.base.base import BaseDatabaseWrapper
    from django.db.models.expressions import Expression


@cache
def fernet() -> MultiFernet:
    return MultiFernet([Fernet(key) for key in settings.FIELD_ENCRYPTION_KEYS])


def search_hash(value: str) -> str:
    """The HMAC-SHA256 of a normalized value, to look it up without decrypting."""
    key = settings.SEARCH_HASH_KEY.encode()
    return hmac.digest(key, value.encode(), "sha256").hex()


class EncryptedTextField(models.TextField[str, str]):
    """Text encrypted in the database. Every save gives another token: never filter."""

    @override
    def get_prep_value(self, value: object) -> object:
        value = super().get_prep_value(value)
        if not isinstance(value, str) or not value:
            return value
        return fernet().encrypt(value.encode()).decode()

    def from_db_value(
        self,
        value: str | None,
        _expression: Expression,
        _connection: BaseDatabaseWrapper,
    ) -> str | None:
        return fernet().decrypt(value).decode() if value else value
```

The service sets both columns, and a lookup uses the hash:

```python
# apps/customers/models.py
from __future__ import annotations

from typing import override

from django.db import models

from core.fields import EncryptedTextField
from core.models import BaseModel


class Customer(BaseModel):
    tax_id = EncryptedTextField()
    tax_id_hash = models.CharField(max_length=64, unique=True, editable=False)

    @override
    def __str__(self) -> str:
        return str(self.public_id)
```

```python
# apps/customers/services.py
from __future__ import annotations

from django.db import transaction

from apps.customers.models import Customer
from core.fields import search_hash


@transaction.atomic
def customer_create(*, tax_id: str) -> Customer:
    tax_id = tax_id.strip().upper()
    customer = Customer(tax_id=tax_id, tax_id_hash=search_hash(tax_id))
    customer.full_clean()
    customer.save()
    return customer
```

```python
# apps/customers/selectors.py
from __future__ import annotations

from apps.customers.models import Customer
from core.fields import search_hash


def customer_get_by_tax_id(*, tax_id: str) -> Customer:
    return Customer.objects.get(tax_id_hash=search_hash(tax_id.strip().upper()))
```

Generate one key of each kind per environment:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"  # DJANGO_FIELD_ENCRYPTION_KEYS
python -c "import secrets; print(secrets.token_urlsafe(64))"                               # DJANGO_SEARCH_HASH_KEY
```

- **Every write sets both columns.** A save of `tax_id` alone leaves the old hash, and the row is then found by its old value: make both read-only in the admin.
- **Exclude both columns from the [audit log](audit-log.md)**, which stores values in clear.
- **Keep the keys apart from the backups.** Without its keys a dump cannot be read; next to them the encryption protects nothing.
- **`dumpdata` writes the values decrypted.** Exclude the model.
- **To rotate:** put the new key first and deploy; save every row again, which encrypts it with the first key; remove the old key and deploy. In batches, read each one with `select_for_update()` in the transaction that writes it (`bulk_update()`), or a change made in between is undone.
- **The hash key never rotates** without computing the column again.

```python
# apps/customers/tests/test_customers.py
from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from cryptography.fernet import Fernet
from django.core.exceptions import ValidationError
from django.db.models import TextField
from django.db.models.functions import Cast

from apps.customers.models import Customer
from apps.customers.selectors import customer_get_by_tax_id
from apps.customers.services import customer_create
from core.fields import fernet

if TYPE_CHECKING:
    from collections.abc import Iterator

    from pytest_django.fixtures import Settings

pytestmark = pytest.mark.django_db

TAX_ID = "XAXX010101000"


@pytest.fixture(autouse=True)
def _fresh_keys() -> Iterator[None]:
    yield
    fernet.cache_clear()


def test_the_database_holds_no_plain_text() -> None:
    customer_create(tax_id=f" {TAX_ID.lower()} ")

    stored = Customer.objects.values_list(Cast("tax_id", TextField()), "tax_id_hash")

    assert TAX_ID not in str(stored.get())
    assert customer_get_by_tax_id(tax_id=TAX_ID).tax_id == TAX_ID


def test_an_old_key_still_decrypts(settings: Settings) -> None:
    customer = customer_create(tax_id=TAX_ID)
    settings.FIELD_ENCRYPTION_KEYS = [
        Fernet.generate_key().decode(),
        *settings.FIELD_ENCRYPTION_KEYS,
    ]
    fernet.cache_clear()

    customer.refresh_from_db()

    assert customer.tax_id == TAX_ID


def test_the_same_value_twice_is_a_duplicate() -> None:
    customer_create(tax_id=TAX_ID)

    with pytest.raises(ValidationError) as error:
        customer_create(tax_id=TAX_ID)

    assert "tax_id_hash" in error.value.message_dict
```
