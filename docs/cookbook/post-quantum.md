# Post-quantum cryptography

What a quantum computer breaks, what it does not, and what to pick when a project adds encryption or signatures. Reviewed in December 2026 against the sources at the end. The template ships no code for this page: the recipes use `cryptography`, which `uv.lock` already holds (51.0.0).

## The short version

- **Passwords (Argon2id) are not at risk.** A password hash is a hash, not public-key cryptography. The only quantum speedup known against it is Grover's generic quadratic one, which does not change the picture for a memory-hard hash. Nothing to change.
- **Encrypt data at rest with AES-256-GCM**, never with RSA or an elliptic curve directly ([encrypted-fields.md](encrypted-fields.md)).
- **Anything that carries a key between two parties (TLS, "encrypt this for a recipient") needs ML-KEM**, in a hybrid with X25519 while the field matures. Data recorded today can be decrypted later, so this is the part with a deadline.
- **Signatures that a third party must verify need ML-DSA.** When the same server signs and verifies, use HMAC-SHA256 (Django's `signing`); no public-key algorithm is involved.
- **Do not add post-quantum code the project does not call** ([ADR 0022](../decisions/0022-the-template-ships-no-helper-its-endpoints-do-not-use.md)). Use the recipes below when a feature needs them.

## What quantum computers break

| Family | Examples | Quantum attack | Consequence |
| --- | --- | --- | --- |
| Public-key key exchange and encryption | RSA, Diffie-Hellman, ECDH, X25519 | Shor: breaks them outright | Replace with ML-KEM (FIPS 203) |
| Public-key signatures | RSA, ECDSA, Ed25519 | Shor: breaks them outright | Replace with ML-DSA (FIPS 204) or SLH-DSA (FIPS 205) |
| Symmetric ciphers, MACs, hashes, password hashes | AES, HMAC, SHA-2, Argon2 | Grover: a generic quadratic speedup | Keep, with 256-bit keys for long-lived secrets |

NIST says every approved symmetric primitive with at least 128 bits of classical security is believed to reach its post-quantum security category 1, and that existing hash, block-cipher, AEAD and KDF standards are "significantly less vulnerable to known quantum attacks" than public-key standards ([IR 8547, section 4.1.3](https://doi.org/10.6028/NIST.IR.8547)). On Grover's algorithm, [NIST's PQC FAQ](https://csrc.nist.gov/projects/post-quantum-cryptography/faqs) adds that it cannot be parallelised without losing most of its speedup, so AES-128 is expected to remain secure for decades and AES-192 and AES-256 "for a very long time".

The dates: NIST will deprecate quantum-vulnerable public-key cryptography after 2030 and disallow it after 2035, and federal high-impact systems must use post-quantum key establishment by 31 December 2030 and signatures by 31 December 2031 (IR 8547, final, October 2026). The threat that exists today is "harvest now, decrypt later": someone records encrypted traffic or data now and decrypts it once a quantum computer exists. That is why key exchange and long-lived encrypted data come first, and why short-lived signatures (a session token, a one-hour link) come last.

## Passwords: Argon2

`core/hashers.py` stores new passwords as Argon2id (`argon2$argon2id$v=19$...`). Django's `Argon2PasswordHasher` uses `argon2.low_level.Type.ID` and argon2-cffi's default 32-byte tag, and the template sets the cost with `DJANGO_ARGON2_TIME_COST` (2), `DJANGO_ARGON2_MEMORY_COST_KIB` (102400, that is 100 MiB) and `DJANGO_ARGON2_PARALLELISM` (8).

Is it post-quantum? It is not public-key cryptography, so Shor's algorithm has nothing to attack: no factoring or discrete logarithm anywhere. The salted hash is built from BLAKE2b ([RFC 9106](https://www.rfc-editor.org/rfc/rfc9106.html)). Grover can in principle reduce a search over `N` candidate passwords to about `sqrt(N)` quantum evaluations, each of them a full memory-hard Argon2 run, and the speedup shrinks as the search is split across machines, which is what a real attack does ([NIST's PQC FAQ](https://csrc.nist.gov/projects/post-quantum-cryptography/faqs) says so of AES key search). None of the sources below describes a quantum attack on Argon2 beyond that generic one. That is the absence of a known attack, not a proof that none exists. OWASP still recommends Argon2id with at least 19 MiB, 2 iterations and 1 lane ([Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)); the template is above that.

What actually protects a password, quantum or not, is its entropy. A guessable password falls to a dictionary long before any quantum computer matters ([argon2-cffi](https://argon2-cffi.readthedocs.io/en/stable/parameters.html) says the same of a one-second hash and the top 10,000 list). The validators in [security.md#passwords](../security.md#passwords) and the login rate limits are the controls that matter.

`PBKDF2PasswordHasher` stays in `PASSWORD_HASHERS` only to verify old hashes. It is PBKDF2-HMAC-SHA256, also symmetric, and Django rehashes to Argon2 on the next login.

## What the template uses

| Use | Primitive | Class | Verdict |
| --- | --- | --- | --- |
| Password hashes | Argon2id, 32-byte tag | Hash, Grover only | Fine. No change |
| Old password hashes | PBKDF2-HMAC-SHA256 (verify only) | Hash, Grover only | Fine; rehashed to Argon2 on login |
| Password-reset tokens, session auth hash, `django.core.signing` | HMAC-SHA256 keyed from `SECRET_KEY` (at least 50 characters, enforced) | MAC, Grover only | Fine. No change |
| Sessions and allauth's `X-Session-Token`, CSRF tokens, emailed codes | Random values (`secrets`, `get_random_string`) compared server-side | No primitive | Fine |
| MFA | Off (`MFA_SUPPORTED_TYPES = []`). TOTP is HMAC-SHA1 (symmetric); WebAuthn signatures are chosen by browsers and authenticators | n/a | Nothing for the template to do |
| JWT | Not used. `pyjwt` is only pulled in by `django-allauth[headless]` | n/a | Nothing to migrate |
| Fields encrypted at rest (cookbook) | Was Fernet (AES-128-CBC + HMAC-SHA256); now AES-256-GCM | Symmetric, 256-bit | Changed: [encrypted-fields.md](encrypted-fields.md) |
| Search hash (cookbook) | HMAC-SHA256 | MAC | Fine |
| Browser to the host proxy | TLS 1.2 and 1.3; key exchange picked by nginx's OpenSSL | Public-key key exchange | Hybrid already, with OpenSSL 3.5 or newer: [TLS](#tls-on-the-host) |
| Django and Celery to Valkey | Plain inside the Compose network; `rediss://` for a managed Valkey | Public-key key exchange | The client and the bundled server both offer hybrid ([below](#postgresql-and-valkey)) |
| Django to PostgreSQL | Plain inside the Compose network; `sslmode=verify-full` for a managed database | Public-key key exchange | The client offers hybrid; the server must set `ssl_groups` ([below](#postgresql-and-valkey)) |
| SMTP, Sentry, S3 | TLS to the provider, through Python's `ssl` | Public-key key exchange | The client offers hybrid; the provider decides |

Nothing in the template needed a code or settings change for post-quantum safety. The one real gap was the encryption recipe's 128-bit cipher, now fixed, and a stale `cryptography==50.0.2` pin in that recipe that would have downgraded the locked 51.0.0.

## Symmetric encryption and hashes

- **Encrypt with AES-256-GCM** (`cryptography`'s `AESGCM`, key from `AESGCM.generate_key(bit_length=256)`), or ChaCha20-Poly1305. [encrypted-fields.md](encrypted-fields.md) has the key ring, the nonce limit and the rotation.
- **Why not Fernet:** it is AES-128-CBC with HMAC-SHA256 ([docs](https://cryptography.io/en/latest/fernet/#implementation)). NIST accepts a 128-bit key. NSA's CNSA 2.0 does not: it requires AES-256 and SHA-384 or SHA-512 ([CNSA 2.0 FAQ](https://media.defense.gov/2022/Sep/07/2003071836/-1/-1/0/CSI_CNSA_2.0_FAQ_.PDF)). A project cannot raise Fernet's key size, so a new design starts at AES-256.
- **Hash with SHA-256 or better; sign shared-secret tokens with HMAC-SHA256**, as Django does. Use SHA-384 or SHA-512 where CNSA 2.0 applies. Never use MD5 or SHA-1 for anything new. Never store a secret that a hash can stand in for.

## Encrypting for someone else's public key

Use HPKE ([RFC 9180](https://www.rfc-editor.org/rfc/rfc9180.html)) with an ML-KEM KEM, not a hand-built combination of X25519 and ML-KEM. `cryptography` has had it since 47.0.0, with the hybrid KEM (X25519 plus ML-KEM-768, "also known as X-Wing" in its docs) built in:

```python
from cryptography.hazmat.primitives.asymmetric import mlkem, x25519
from cryptography.hazmat.primitives.hpke import (
    AEAD,
    KDF,
    KEM,
    MLKEM768X25519PrivateKey,
    Suite,
)

suite = Suite(KEM.MLKEM768_X25519, KDF.HKDF_SHA256, AEAD.AES_256_GCM)

# The recipient generates this once and keeps the private key in a secret store.
private_key = MLKEM768X25519PrivateKey(
    mlkem.MLKEM768PrivateKey.generate(),
    x25519.X25519PrivateKey.generate(),
)
public_key = private_key.public_key()

# Anyone with the public key. `info` binds the message to this use.
sealed = suite.encrypt(b"export", public_key, info=b"myapp/export/v1")

plaintext = suite.decrypt(sealed, private_key, info=b"myapp/export/v1")
```

NIST recommends ML-KEM-768 as the default parameter set (IR 8547, section 4.1.2). Where CNSA 2.0 applies, use `KEM.MLKEM1024` (pure ML-KEM-1024), `KDF.HKDF_SHA384` and `AEAD.AES_256_GCM`; CNSA 2.0's table lists ML-KEM-1024 on its own. Both suites ran against `cryptography` 51.0.0 when this page was written.

## Signing for a third party

Use ML-DSA ([FIPS 204](https://csrc.nist.gov/pubs/fips/204/final)): ML-DSA-65 by default, ML-DSA-87 for CNSA 2.0. A signature is 3,309 bytes with ML-DSA-65, so it does not fit a cookie or a short URL.

```python
from cryptography.hazmat.primitives.asymmetric.mldsa import MLDSA65PrivateKey

private_key = MLDSA65PrivateKey.generate()
public_key = private_key.public_key()

# The context (up to 255 bytes) keeps a signature from one use out of another.
signature = private_key.sign(b"the document", b"myapp/invoice/v1")
# Raises InvalidSignature when the signature, the message or the context differ.
public_key.verify(signature, b"the document", b"myapp/invoice/v1")
```

For a token only this server issues and reads, skip public-key signatures: `django.core.signing` (HMAC-SHA256) is already quantum-safe and far smaller. SLH-DSA (FIPS 205) is not in `cryptography` 51.0.0, which has no `slh_dsa` module; do not add a second library for it without a requirement.

## TLS on the host

TLS ends at nginx on the host ([deploy.md#tls](../deploy.md#tls)), outside the images. Two facts decide whether a browser gets a post-quantum key exchange:

1. **The hybrid group `X25519MLKEM768` ([RFC 10024](https://www.rfc-editor.org/rfc/rfc10024.html), TLS 1.3) needs OpenSSL 3.5 or newer.** OpenSSL 3.5 added ML-KEM and made `X25519MLKEM768` the first key share of its default group list, with `X25519` as the second ([OpenSSL 3.5 CHANGES](https://github.com/openssl/openssl/blob/openssl-3.5/CHANGES.md)).
2. **nginx's `ssl_ecdh_curve` defaults to `auto`, which "instructs nginx to use a list built into the OpenSSL library"** ([nginx docs](https://nginx.org/en/docs/http/ngx_http_ssl_module.html#ssl_ecdh_curve)). The sample in [NEXT-STEPS.md#nginx](../NEXT-STEPS.md#nginx) does not set `ssl_ecdh_curve` (Mozilla's generator pins a list matched to the OpenSSL version it is given), so it is already hybrid on a host whose nginx links OpenSSL 3.5 or newer, and classical on an older one. It stays that way on purpose: pinning a group list, say `ssl_ecdh_curve X25519MLKEM768:X25519`, makes nginx refuse to start on an OpenSSL without ML-KEM, and freezes the list when the next group appears. `scripts/checks/nginx_sample.py` fails if the sample pins one.

Check the host, with the sample's server name:

```bash
nginx -V 2>&1 | grep -i openssl        # "built with OpenSSL 3.5" or newer
echo | openssl s_client -connect example.com:443 -servername example.com 2>&1 | grep "Negotiated TLS1.3 group"
# Negotiated TLS1.3 group: X25519MLKEM768
```

This was run on nginx 1.26.3 with OpenSSL 3.5.9: a default client negotiated `X25519MLKEM768`, a client limited to X25519 fell back to `X25519`, and a TLS 1.2 client still connected. Python's `ssl` in the production image negotiated `X25519MLKEM768` against the same nginx, and the image now on `python:3.14.11-slim` (OpenSSL 3.5.10) completes TLS 1.3 with a server limited to `X25519MLKEM768`; nginx's `$ssl_curve` log variable shows it per request (`0x11ec` is that group's code point).

The sample as it is now was run again on three builds, with `openssl s_client` and curl 8.14.1 (OpenSSL 3.5.9) as clients: the official `nginx:stable` image (nginx 1.30.8, OpenSSL 3.5.9) and Debian 13's package (nginx 1.26.3, OpenSSL 3.5.10) negotiated `X25519MLKEM768`; Ubuntu 24.04's package (nginx 1.24.0, OpenSSL 3.0.13) negotiated `X25519`. All three refused TLS 1.0 and 1.1, accepted on TLS 1.2 only the ECDHE AEAD ciphers of the sample, with an RSA and with an ECDSA certificate, resumed TLS 1.2 and 1.3 sessions from the cache, and sent no session ticket on TLS 1.2.

The certificate's signature is a separate matter. RSA and ECDSA certificates are not post-quantum, and moving to post-quantum ones depends on the CA and the browsers, outside the template; this review did not check whether any public CA issues them. A signature cannot be recorded now and forged into a past session later the way a key exchange can be decrypted, which is why key exchange moves first.

## PostgreSQL and Valkey

The bundled containers talk plain TCP inside the Compose network. When a managed service is used over a network:

- **Valkey** (`rediss://...?ssl_cert_reqs=required`, [deploy.md](../deploy.md#managed-postgresql-or-valkey)) has no group setting and uses OpenSSL's defaults. The pinned `valkey/valkey:9.2.2-alpine3.25` links OpenSSL 3.5.10 and negotiated `X25519MLKEM768` with a default client.
- **PostgreSQL** defaults `ssl_groups` to `X25519:prime256v1` ([PostgreSQL 19 docs](https://www.postgresql.org/docs/19/runtime-config-connection.html#GUC-SSL-GROUPS)), so a connection is classical until the operator sets `ssl_groups = 'X25519MLKEM768:X25519:prime256v1'` on a server built with OpenSSL 3.5 or newer. The pinned `postgres:19.0-alpine3.24` negotiated `X25519` with the default and `X25519MLKEM768` with that setting. Keep the classical groups in the list so older clients still connect. Use `sslmode=verify-full` in `DATABASE_URL` either way.
- **The clients** in the production image use its system OpenSSL, 3.5.10 (`libssl3t64` from Debian, shared by Python's `ssl` and by `libpq5`, which `psycopg` loads). Against a server limited to `ssl_groups = 'X25519MLKEM768'`, the image's `libpq` 17.12 connected over TLS 1.3, so it offers the hybrid group. **Managed providers** (SMTP, Sentry, S3, a managed database) decide on their side.

## When to revisit

- A library the project uses ships an ML-KEM or ML-DSA API: prefer it to `cryptography` only if it is a FIPS 140 module the project requires.
- NIST finalises FN-DSA (FIPS 206, in development) or HQC: they are additional options, not replacements for the above.
- A CA issues post-quantum certificates the browsers trust: update the TLS section.
- NIST SP 800-131A or CNSA 2.0 changes a size or a date.

## Sources

- NIST, [IR 8547, Transition to Post-Quantum Cryptography Standards](https://doi.org/10.6028/NIST.IR.8547) (final, October 2026): timeline, symmetric primitives, ML-KEM-768 default.
- NIST, [FIPS 203 (ML-KEM)](https://csrc.nist.gov/pubs/fips/203/final), [FIPS 204 (ML-DSA)](https://csrc.nist.gov/pubs/fips/204/final), [FIPS 205 (SLH-DSA)](https://csrc.nist.gov/pubs/fips/205/final), all published 13 August 2024; [PQC standardization status and FAQ](https://csrc.nist.gov/projects/post-quantum-cryptography/post-quantum-cryptography-standardization) (FN-DSA in development; HQC selected March 2025).
- NIST, [SP 800-38D](https://csrc.nist.gov/pubs/sp/800/38/d/final), section 8.3: the 2^32 limit on random-nonce GCM.
- NSA, [CNSA 2.0 FAQ, version 2.2, October 2026](https://media.defense.gov/2022/Sep/07/2003071836/-1/-1/0/CSI_CNSA_2.0_FAQ_.PDF): AES-256, ML-KEM-1024, ML-DSA-87, SHA-384 or SHA-512.
- IETF, [RFC 9106 (Argon2)](https://www.rfc-editor.org/rfc/rfc9106.html), [RFC 9180 (HPKE)](https://www.rfc-editor.org/rfc/rfc9180.html), [RFC 10024 (hybrid ML-KEM for TLS 1.3)](https://www.rfc-editor.org/rfc/rfc10024.html).
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html); argon2-cffi, [choosing parameters](https://argon2-cffi.readthedocs.io/en/stable/parameters.html); Django, [passwords](https://docs.djangoproject.com/en/6.0/topics/auth/passwords/) and [signing](https://docs.djangoproject.com/en/6.0/topics/signing/).
- `cryptography`, [ML-KEM](https://cryptography.io/en/latest/hazmat/primitives/asymmetric/mlkem/), [ML-DSA](https://cryptography.io/en/latest/hazmat/primitives/asymmetric/mldsa/), [HPKE](https://cryptography.io/en/latest/hazmat/primitives/hpke/), [Fernet](https://cryptography.io/en/latest/fernet/).
- OpenSSL, [3.5 CHANGES](https://github.com/openssl/openssl/blob/openssl-3.5/CHANGES.md); nginx, [ngx_http_ssl_module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html); PostgreSQL, [connection settings](https://www.postgresql.org/docs/19/runtime-config-connection.html).
