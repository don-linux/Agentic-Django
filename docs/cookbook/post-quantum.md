# Post-quantum cryptography

What to pick when a feature needs new cryptography ([NIST IR 8547](https://doi.org/10.6028/NIST.IR.8547)).

- **Passwords (Argon2id)**: not at risk. Nothing to change.
- **Data at rest**: AES-256-GCM ([encrypted-fields.md](encrypted-fields.md)). Not Fernet (AES-128).
- **Tokens this server issues and reads**: `django.core.signing` (HMAC-SHA256), already quantum-safe.
- **Encrypting for someone else's key**: HPKE with `KEM.MLKEM768_X25519` from [`cryptography`](https://cryptography.io/en/latest/hazmat/primitives/hpke/) (`KEM.MLKEM1024` where CNSA 2.0 applies).
- **Signatures a third party verifies**: ML-DSA-65 ([`cryptography` ML-DSA](https://cryptography.io/en/latest/hazmat/primitives/asymmetric/mldsa/), [FIPS 204](https://csrc.nist.gov/pubs/fips/204/final)). Signatures are about 3.3 KB.
- Don't add this code until a feature calls it.

## TLS on the host

nginx with OpenSSL 3.5 or newer negotiates the hybrid `X25519MLKEM768` by default ([RFC 10024](https://www.rfc-editor.org/rfc/rfc10024.html)). Don't set `ssl_ecdh_curve` in the [nginx sample](../NEXT-STEPS.md#nginx): pinning a list breaks older OpenSSL builds.

```bash
nginx -V 2>&1 | grep -i openssl        # "built with OpenSSL 3.5" or newer
echo | openssl s_client -connect example.com:443 -servername example.com 2>&1 | grep "Negotiated TLS1.3 group"
```

## PostgreSQL and Valkey

A managed Valkey uses OpenSSL's defaults. A managed PostgreSQL stays classical until its operator sets `ssl_groups = 'X25519MLKEM768:X25519:prime256v1'` ([PostgreSQL: ssl_groups](https://www.postgresql.org/docs/current/runtime-config-connection.html#GUC-SSL-GROUPS)).
