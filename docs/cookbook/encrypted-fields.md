# Encrypting sensitive fields

For national IDs, tax IDs or third-party tokens that a stolen dump must not reveal. The field stores [Fernet](https://cryptography.io/en/latest/fernet/) tokens, and a keyed hash in a second column finds a row by its value.

Run `uv add --no-sync cryptography` with `==`, then rebuild (`docker compose -f docker/dev/compose.yaml up -d --build`). Production does not start without the keys; development and tests use fixed ones:

```python
# config/settings/env.py, in ProductionEnv
# Comma-separated Fernet keys: the first encrypts, all of them decrypt.
DJANGO_FIELD_ENCRYPTION_KEYS: Annotated[
    list[RealSecret], NoDecode, BeforeValidator(split_commas), Field(min_length=1)
]
DJANGO_SEARCH_HASH_KEY: RealSecret
```

```python
# config/settings/base.py: for development and tests; production.py sets the real ones.
FIELD_ENCRYPTION_KEYS = ["A" * 43 + "="]
SEARCH_HASH_KEY = "development"
```

```python
# config/settings/production.py
FIELD_ENCRYPTION_KEYS = [
    key.get_secret_value() for key in _env.DJANGO_FIELD_ENCRYPTION_KEYS
]
SEARCH_HASH_KEY = _env.DJANGO_SEARCH_HASH_KEY.get_secret_value()
```

Add both variables, as `change-me`, to `docker/prod/.env.example`; a throwaway value for each to the `collectstatic` step of `docker/prod/Dockerfile`, to `scripts/smoke-production.sh` and to `PRODUCTION_ENV` in `core/tests/production_settings.py`; and another for `DJANGO_FIELD_ENCRYPTION_KEYS` to `OTHER_VALUES` in `core/tests/test_settings_env.py`.

The field:

```python
# core/fields.py
from __future__ import annotations

import hmac
from functools import cache
from typing import TYPE_CHECKING
from typing import override

from cryptography.fernet import Fernet
from cryptography.fernet import MultiFernet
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
class Customer(BaseModel):
    tax_id = EncryptedTextField()
    tax_id_hash = models.CharField(max_length=64, unique=True, editable=False)


# apps/customers/services.py
@transaction.atomic
def customer_create(*, tax_id: str) -> Customer:
    tax_id = tax_id.strip().upper()
    customer = Customer(tax_id=tax_id, tax_id_hash=search_hash(tax_id))
    customer.full_clean()
    customer.save()
    return customer


# apps/customers/selectors.py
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

Test that a value survives a save and a reload, that the column holds no plain text, that a row written with the old key is still read after a new one is added (`fernet.cache_clear()`), and that the same value twice is a duplicate.
