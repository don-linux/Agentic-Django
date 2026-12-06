# Encrypting sensitive fields

Opt-in, for a project that stores national IDs, tax IDs, TOTP secrets, or third-party API tokens. The template ships no encryption code, setting, or dependency. Encrypted columns cannot be filtered, ordered, or indexed by value: look them up by a separate search hash.

## Option A: a small helper (recommended)

Add `cryptography` as a direct dependency, pinned to the version already in `uv.lock` (`uv add --no-sync "cryptography==50.0.2"` on the host), and two settings read from the environment. List both in the tables of `docs/environment/` and, commented out, in `.env.example` and `docker/prod/.env.example`: `scripts/checks/env_reference.py` fails while a variable the code reads is undocumented.

```python
# config/settings/env.py, in BaseEnv
# Comma separated Fernet keys: the first one encrypts, all of them decrypt.
DJANGO_FIELD_ENCRYPTION_KEYS: CommaSecrets = []
# HMAC key for search hashes (lookups and unique constraints on encrypted values).
DJANGO_SEARCH_HASH_KEY: SecretStr = SecretStr("")

# config/settings/base.py
FIELD_ENCRYPTION_KEYS = [
    key.get_secret_value() for key in _env.DJANGO_FIELD_ENCRYPTION_KEYS
]
SEARCH_HASH_KEY = _env.DJANGO_SEARCH_HASH_KEY.get_secret_value()
```

```python
# core/crypto.py
from __future__ import annotations

import hashlib
import hmac
from functools import cache
from typing import TYPE_CHECKING

from cryptography.fernet import Fernet
from cryptography.fernet import MultiFernet
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

if TYPE_CHECKING:
    from collections.abc import Callable


@cache
def _fernet() -> MultiFernet:
    # Raises only when the helper is used, so projects without encrypted fields
    # need no keys. Tests that override the keys call _fernet.cache_clear().
    if not settings.FIELD_ENCRYPTION_KEYS:
        msg = "DJANGO_FIELD_ENCRYPTION_KEYS is empty (docs/security.md)."
        raise ImproperlyConfigured(msg)
    return MultiFernet([Fernet(key) for key in settings.FIELD_ENCRYPTION_KEYS])


def encrypt_str(value: str) -> str:
    return _fernet().encrypt(value.encode()).decode()


def decrypt_str(token: str) -> str:
    return _fernet().decrypt(token.encode()).decode()


def search_hash(value: str, *, normalize: Callable[[str], str] = str.strip) -> str:
    """HMAC-SHA256 of the normalized value, for exact lookups (64 hex characters)."""
    if not settings.SEARCH_HASH_KEY:
        msg = "DJANGO_SEARCH_HASH_KEY is empty (docs/security.md)."
        raise ImproperlyConfigured(msg)
    digest = hmac.new(
        settings.SEARCH_HASH_KEY.encode(), normalize(value).encode(), hashlib.sha256
    )
    return digest.hexdigest()
```

```python
# core/fields.py
from __future__ import annotations

from typing import TYPE_CHECKING
from typing import override

from django.db import models
from django.db.models.expressions import Combinable

from core.crypto import decrypt_str
from core.crypto import encrypt_str

if TYPE_CHECKING:
    from django.db.backends.base.base import BaseDatabaseWrapper
    from django.db.models.expressions import Expression


class EncryptedTextField(models.TextField[str | Combinable, str]):
    """Stores Fernet ciphertext and reads back plaintext. Never filter on it."""

    @override
    def get_prep_value(self, value: object) -> object:
        value = super().get_prep_value(value)
        if not isinstance(value, str) or not value:
            return value
        return encrypt_str(value)

    def from_db_value(
        self,
        value: str | None,
        expression: Expression,
        connection: BaseDatabaseWrapper,
    ) -> str | None:
        if not value:
            return value
        return decrypt_str(value)
```

`dumpdata` and Django's serializers read the decrypted value, so a dump of a model with an encrypted field holds plaintext: exclude those models from dumps (`--exclude customers.Customer`) or treat the dump as a secret.

A model keeps the hash next to the encrypted value, and the service sets both:

```python
# apps/customers/models.py
from typing import TYPE_CHECKING

from django.db import models

from core.fields import EncryptedTextField
from core.models import BaseModel  # docs/cookbook/base-model.md

if TYPE_CHECKING:
    from django.db.models.expressions import Combinable


def normalize_tax_id(value: str) -> str:
    """The form the search hash is computed from: services and selectors share it."""
    return value.strip().upper()


class Customer(BaseModel):
    tax_id: EncryptedTextField = EncryptedTextField()
    tax_id_hash: models.CharField[str | int | Combinable, str] = models.CharField(
        max_length=64, unique=True, editable=False
    )


# apps/customers/services.py
from django.db import transaction

from apps.customers.models import Customer
from apps.customers.models import normalize_tax_id
from core.crypto import search_hash


@transaction.atomic
def customer_create(*, tax_id: str) -> Customer:
    customer = Customer(
        tax_id=tax_id,
        tax_id_hash=search_hash(tax_id, normalize=normalize_tax_id),
    )
    customer.full_clean()
    customer.save()
    return customer


# apps/customers/selectors.py
from apps.customers.models import Customer
from apps.customers.models import normalize_tax_id
from core.crypto import search_hash


def customer_get_by_tax_id(*, tax_id: str) -> Customer:
    return Customer.objects.get(
        tax_id_hash=search_hash(tax_id, normalize=normalize_tax_id)
    )
```

Generate the keys once per environment. They differ from each other and from `SECRET_KEY`:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"  # DJANGO_FIELD_ENCRYPTION_KEYS
python -c "import secrets; print(secrets.token_urlsafe(64))"  # DJANGO_SEARCH_HASH_KEY
```

**Backups:** store the keys apart from the database dumps. A dump without its keys cannot be read, and a dump stored next to its keys makes the encryption pointless.

**Rotation:**

1. Prepend the new key to `DJANGO_FIELD_ENCRYPTION_KEYS` and deploy: new writes use it, and old values still decrypt.
2. Re-encrypt in batches with a management command. Loading a row decrypts it with whichever key matches, and saving encrypts it with the first key, which is what `MultiFernet.rotate()` does token by token. `bulk_update()` leaves `updated_at` alone, which suits a re-encryption.

   ```python
   # apps/customers/management/commands/reencrypt_customers.py
   from typing import override

   from django.core.management.base import BaseCommand
   from django.db import transaction

   from apps.customers.models import Customer

   BATCH_SIZE = 500


   class Command(BaseCommand):
       help = "Re-encrypt Customer.tax_id with the first DJANGO_FIELD_ENCRYPTION_KEYS key."

       @override
       def handle(self, *args: object, **options: object) -> None:
           # Pages by primary key instead of iterator(): no server-side cursor
           # stays open across the batches' transactions.
           last_pk = 0
           while batch := list(
               Customer.objects.only("pk", "tax_id")
               .filter(pk__gt=last_pk)
               .order_by("pk")[:BATCH_SIZE]
           ):
               self._save(batch)
               last_pk = batch[-1].pk

       @staticmethod
       def _save(batch: list[Customer]) -> None:
           with transaction.atomic():
               Customer.objects.bulk_update(batch, ["tax_id"])
   ```

3. Remove the old key and deploy again.

The search-hash key cannot rotate without recomputing every `*_hash` column from the plaintext. Pick it once and keep it.

**Testing tips:** round-trip a value through save and reload; prepend a new key and check that a value encrypted with the old key still reads; check that the normalized hash is stable (`" ab12 "` and `"AB12"` give the same hash); call `_fernet.cache_clear()` when a test overrides the keys. The model, services and selectors share `normalize_tax_id` from the model module, the lowest layer of the app.

## Option B: django-fernet-encrypted-fields

This package **does not read a `FIELD_ENCRYPTION_KEY` setting**. It derives its keys with PBKDF2 from `SECRET_KEY` (plus `SECRET_KEY_FALLBACKS`) and `SALT_KEY`, which can be a list so salts rotate like keys. Consequences:

- Rotating or losing `SECRET_KEY` without keeping the old value in `SECRET_KEY_FALLBACKS` makes every encrypted value unreadable. The rotation steps in [Rotating SECRET_KEY](../security.md#rotating-secret_key) must keep the old key as long as rows encrypted with it exist.
- `SECRET_KEY` and `SALT_KEY` must both be backed up, apart from the database.

Option A keeps dedicated keys, so `SECRET_KEY` rotation never touches encrypted data.
