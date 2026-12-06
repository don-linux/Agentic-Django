# Encrypting sensitive fields

Opt-in, for a project that stores national IDs, tax IDs, TOTP secrets, or third-party API tokens. The template ships no encryption code, setting, or dependency. Encrypted columns cannot be filtered, ordered, or indexed by value: look them up by a separate search hash. The cipher is AES-256-GCM, which is what NIST and NSA's CNSA 2.0 accept for data that must stay secret once quantum computers exist ([post-quantum.md](post-quantum.md)).

## Option A: a small helper (recommended)

Add `cryptography` as a direct dependency (`uv add --no-sync cryptography` on the host; `uv.lock` already holds it through `django-allauth[headless]`, and a direct dependency stays when that extra changes), and two settings read from the environment. List both in the tables of `docs/environment/` and, commented out, in `.env.example` and `docker/prod/.env.example`: `scripts/checks/env_reference.py` fails while a variable the code reads is undocumented.

```python
# config/settings/env.py, in BaseEnv
# Comma separated AES-256 keys, each 32 random bytes in URL-safe base64: the first
# one encrypts, all of them decrypt.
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

import base64
import binascii
import contextlib
import hashlib
import hmac
import os
from functools import cache
from typing import TYPE_CHECKING

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

if TYPE_CHECKING:
    from collections.abc import Callable

VERSION = b"\x01"
KEY_BYTES = 32  # AES-256
NONCE_BYTES = 12  # the 96-bit nonce GCM is specified for


class InvalidCiphertextError(ValueError):
    """The value is not ours, is truncated, or no configured key decrypts it."""


@cache
def _keys() -> tuple[AESGCM, ...]:
    # Raises only when the helper is used, so projects without encrypted fields
    # need no keys. Tests that override the keys call _keys.cache_clear().
    if not settings.FIELD_ENCRYPTION_KEYS:
        msg = "DJANGO_FIELD_ENCRYPTION_KEYS is empty (docs/security.md)."
        raise ImproperlyConfigured(msg)
    keys: list[AESGCM] = []
    for encoded in settings.FIELD_ENCRYPTION_KEYS:
        try:
            raw = base64.urlsafe_b64decode(encoded)
        except binascii.Error:
            raw = b""
        if len(raw) != KEY_BYTES:
            msg = "DJANGO_FIELD_ENCRYPTION_KEYS holds a key that is not 32 bytes."
            raise ImproperlyConfigured(msg)
        keys.append(AESGCM(raw))
    return tuple(keys)


def encrypt_str(value: str) -> str:
    # A fresh random nonce per value. NIST SP 800-38D 8.3 caps random nonces at
    # 2**32 encryptions per key: rotate the key long before that.
    nonce = os.urandom(NONCE_BYTES)
    sealed = _keys()[0].encrypt(nonce, value.encode(), None)
    return base64.urlsafe_b64encode(VERSION + nonce + sealed).decode()


def decrypt_str(token: str) -> str:
    try:
        data = base64.urlsafe_b64decode(token)
    except binascii.Error as error:
        raise InvalidCiphertextError from error
    header = 1 + NONCE_BYTES
    if data[:1] != VERSION or len(data) <= header:
        raise InvalidCiphertextError
    nonce, sealed = data[1:header], data[header:]
    for key in _keys():
        with contextlib.suppress(InvalidTag):
            return key.decrypt(nonce, sealed, None).decode()
    raise InvalidCiphertextError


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
    """Stores AES-256-GCM ciphertext and reads back plaintext. Never filter on it."""

    @override
    def get_prep_value(self, value: object) -> object:
        value = super().get_prep_value(value)
        if not isinstance(value, str) or not value:
            return value
        return encrypt_str(value)

    def from_db_value(
        self,
        value: str | None,
        _expression: Expression,
        _connection: BaseDatabaseWrapper,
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

Generate the keys once per environment. They differ from each other and from `SECRET_KEY`. An encryption key is 32 bytes, so the first command prints 44 characters; `_keys()` refuses anything else, because AES accepts 16 and 24 bytes too and a short key would silently be AES-128:

```bash
python -c "import base64; from cryptography.hazmat.primitives.ciphers.aead import AESGCM; print(base64.urlsafe_b64encode(AESGCM.generate_key(bit_length=256)).decode())"  # DJANGO_FIELD_ENCRYPTION_KEYS
python -c "import secrets; print(secrets.token_urlsafe(64))"  # DJANGO_SEARCH_HASH_KEY
```

**Backups:** store the keys apart from the database dumps. A dump without its keys cannot be read, and a dump stored next to its keys makes the encryption pointless.

**Nonces:** each value gets a fresh random 96-bit nonce. NIST SP 800-38D (section 8.3) caps random-nonce GCM at 2^32 encryptions under one key, about four billion values. Rotate well before a table could get there, and count every save, because a row is re-encrypted each time it is written.

**Rotation:**

1. Prepend the new key to `DJANGO_FIELD_ENCRYPTION_KEYS` and deploy: new writes use it, and old values still decrypt (`decrypt_str` tries each key; a wrong key fails GCM's tag check, it never returns garbage).
2. Re-encrypt in batches with a management command. Loading a row decrypts it with whichever key matches, and saving encrypts it with the first key, which re-encrypts every value under the new key. `bulk_update()` leaves `updated_at` alone, which suits a re-encryption.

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

**Testing tips:** round-trip a value through save and reload; prepend a new key and check that a value encrypted with the old key still reads; check that the normalized hash is stable (`" ab12 "` and `"AB12"` give the same hash); check that a tampered value, a value cut short and a key that is not 32 bytes are refused; call `_keys.cache_clear()` when a test overrides the keys. The model, services and selectors share `normalize_tax_id` from the model module, the lowest layer of the app.

## Option B: django-fernet-encrypted-fields

Fernet encrypts with AES-128-CBC and authenticates with HMAC-SHA256 ([the `cryptography` docs](https://cryptography.io/en/latest/fernet/#implementation)). That is a 128-bit key: acceptable to NIST ([post-quantum.md](post-quantum.md#symmetric-encryption-and-hashes)) but below CNSA 2.0's AES-256, and it cannot be raised, because Fernet has no other key size. Pick this option only where the 128-bit margin is acceptable.

This package **does not read a `FIELD_ENCRYPTION_KEY` setting**. It derives its keys with PBKDF2 from `SECRET_KEY` (plus `SECRET_KEY_FALLBACKS`) and `SALT_KEY`, which can be a list so salts rotate like keys. Consequences:

- Rotating or losing `SECRET_KEY` without keeping the old value in `SECRET_KEY_FALLBACKS` makes every encrypted value unreadable. The rotation steps in [Rotating SECRET_KEY](../security.md#rotating-secret_key) must keep the old key as long as rows encrypted with it exist.
- `SECRET_KEY` and `SALT_KEY` must both be backed up, apart from the database.

Option A keeps dedicated keys, so `SECRET_KEY` rotation never touches encrypted data.
